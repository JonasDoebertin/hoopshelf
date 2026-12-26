import { api } from '#lib/api/client.js';
import { refreshLibrary } from '#lib/api/refresh-library.js';
import type { components } from '#lib/api/schema.js';
import {
	failureFromErrorBody,
	hasErrorCode,
	UploadFailure,
	uploadZip,
	type UploadErrorBody
} from '#lib/api/upload.js';
import { t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import { failure, isFinished, onlyAwaitsSuggestions, UploadItem } from './upload-item.svelte.js';

type JobOut = components['schemas']['JobOut'];

export type UploadDependencies = {
	uploadZip: typeof uploadZip;
	getJob: (jobId: string) => Promise<JobOut>;
	listJobs: () => Promise<JobOut[]>;
	refreshLibrary: () => Promise<unknown>;
};

const POLL_INTERVAL_MS = 500;
/** The person deleted the pattern while its job ran; nothing failed. */
const DISCARDED = 'discarded';
/** The sign-in page takes over, and a job still running is picked up again afterwards. */
const SIGN_IN_REQUIRED = 'sign_in_required';

export async function fetchUploadJob(jobId: string): Promise<JobOut> {
	const { data, error, response } = await api.GET('/api/uploads/{job_id}', {
		params: { path: { job_id: jobId } }
	});
	if (data) return data;
	if (hasErrorCode(error)) throw failureFromErrorBody(error);
	throw new Error(`Polling the upload answered ${response.status}`);
}

const defaultDependencies: UploadDependencies = {
	uploadZip,
	getJob: fetchUploadJob,
	async listJobs() {
		const { data } = await api.GET('/api/uploads');
		return data?.jobs ?? [];
	},
	refreshLibrary
};

/**
 * The ZIPs on their way into the library. They are sent one after another, and the next one
 * is sent while the server still works on those before it.
 */
export class UploadStore {
	items = $state.raw<UploadItem[]>([]);

	#dependencies: UploadDependencies;
	#run = 0;
	#abort: AbortController | null = null;
	#pollTimer: ReturnType<typeof setTimeout> | undefined;
	#polling = false;

	constructor(dependencies: UploadDependencies = defaultDependencies) {
		this.#dependencies = dependencies;
	}

	/** The upload when it is the only one; several are shown as a queue. */
	get single(): UploadItem | null {
		return this.items.length === 1 ? this.items[0] : null;
	}

	get busy(): boolean {
		return this.items.some((item) => item.unfinished);
	}

	/** Whether closing the tab now would lose a ZIP. */
	get sending(): boolean {
		return this.items.some((item) => item.phase === 'waiting' || item.phase === 'uploading');
	}

	get newPatternCount(): number {
		const patternIds = this.items.map((item) => item.newPatternId).filter((id) => id !== null);
		return patternIds.filter((id, index) => patternIds.indexOf(id) === index).length;
	}

	/** Adds the files to the uploads under way, or starts over once those are finished. */
	async start(files: File[]): Promise<void> {
		if (files.length === 0) return;
		if (!this.busy) this.dismiss();
		this.items = [...this.items, ...files.map((file) => UploadItem.ofFile(file))];
		if (this.#abort === null) await this.#transferWaiting(this.#run);
	}

	async resume(): Promise<void> {
		if (this.items.length > 0) return;
		const run = this.#run;
		let jobs: JobOut[];
		try {
			jobs = await this.#dependencies.listJobs();
		} catch {
			return;
		}
		if (run !== this.#run || this.items.length > 0) return;
		const uploads = jobs.filter((job) => job.kind === 'ingest' && !onlyAwaitsSuggestions(job));
		const resumed = uploads.map((job) => ({ item: UploadItem.ofJob(job), job }));
		this.items = resumed.map(({ item }) => item);
		for (const { item, job } of resumed) this.#follow(item, job);
	}

	dismiss(): void {
		this.#run += 1;
		clearTimeout(this.#pollTimer);
		this.#pollTimer = undefined;
		this.#polling = false;
		this.#abort?.abort();
		this.#abort = null;
		this.items = [];
	}

	/** The pattern was deleted elsewhere, so a link to it would lead nowhere. */
	forgetPattern(patternId: number): void {
		this.items = this.items.filter((item) => item.unfinished || item.patternId !== patternId);
	}

	async #transferWaiting(run: number): Promise<void> {
		while (run === this.#run) {
			const next = this.items.find((item) => item.phase === 'waiting');
			if (!next?.file) return;
			await this.#transfer(next, next.file, run);
		}
	}

	async #transfer(item: UploadItem, file: File, run: number): Promise<void> {
		item.beginTransfer();
		const abort = new AbortController();
		this.#abort = abort;
		try {
			const answer = await this.#dependencies.uploadZip(
				file,
				(sent, total) => {
					if (run === this.#run) item.recordProgress(sent, total);
				},
				abort.signal
			);
			if (run !== this.#run) return;
			this.#abort = null;
			if (answer.outcome === 'duplicate_zip') {
				item.existing = answer.existing;
				item.phase = 'duplicate';
			} else {
				this.#follow(item, answer.job);
			}
		} catch (error) {
			if (run !== this.#run) return;
			this.#abort = null;
			this.#fail(item, error instanceof UploadFailure ? error : failure('connection_lost'));
		}
	}

	#follow(item: UploadItem, job: JobOut): void {
		item.job = job;
		item.secondsLeft = null;
		if (!isFinished(job) && !onlyAwaitsSuggestions(job)) {
			item.phase = 'processing';
			this.#schedulePoll();
			return;
		}
		if ((job.state === 'done' || onlyAwaitsSuggestions(job)) && job.pattern_id !== null) {
			item.phase = 'ready';
			item.awaitsSuggestions = onlyAwaitsSuggestions(job);
			if (item.awaitsSuggestions) this.#schedulePoll();
		} else if (job.error?.code === DISCARDED) {
			this.#remove(item);
		} else {
			this.#fail(item, job.error ?? failure('internal_error'));
		}
		void this.#dependencies.refreshLibrary().catch(() => undefined);
	}

	#schedulePoll(): void {
		if (this.#polling) return;
		this.#polling = true;
		this.#pollTimer = setTimeout(() => void this.#poll(this.#run), POLL_INTERVAL_MS);
	}

	/**
	 * The server works on one ZIP at a time, in their order, and asks for AI suggestions
	 * after that. So asking about the first one is enough until it is finished.
	 */
	async #poll(run: number): Promise<void> {
		const isProcessing = (item: UploadItem) => item.phase === 'processing';
		const awaitsSuggestions = (item: UploadItem) => item.awaitsSuggestions;
		const isCurrent = this.items.some(isProcessing) ? isProcessing : awaitsSuggestions;
		for (const item of this.items.filter(isCurrent)) {
			await this.#refresh(item, run);
			if (run !== this.#run) return;
			if (isCurrent(item)) break;
		}
		this.#polling = false;
		if (this.items.some((item) => isProcessing(item) || awaitsSuggestions(item))) {
			this.#schedulePoll();
		}
	}

	async #refresh(item: UploadItem, run: number): Promise<void> {
		if (!item.job) return;
		let job: JobOut;
		try {
			job = await this.#dependencies.getJob(item.job.id);
		} catch (error) {
			if (run !== this.#run || !(error instanceof UploadFailure)) return;
			if (item.phase === 'ready') item.awaitsSuggestions = false;
			else this.#fail(item, error);
			return;
		}
		if (run !== this.#run) return;
		if (item.phase === 'ready') this.#followSuggestions(item, job);
		else this.#follow(item, job);
	}

	/** The pattern stays ready whatever happens here; only the wait for its suggestions ends. */
	#followSuggestions(item: UploadItem, job: JobOut): void {
		item.job = job;
		item.awaitsSuggestions = onlyAwaitsSuggestions(job);
		if (job.error?.code === DISCARDED) this.#remove(item);
	}

	#remove(item: UploadItem): void {
		this.items = this.items.filter((other) => other !== item);
	}

	#fail(item: UploadItem, error: UploadErrorBody): void {
		if (error.code === SIGN_IN_REQUIRED) {
			this.dismiss();
			toasts.show(t('error.sign_in_required'), { tone: 'danger' });
			return;
		}
		item.fail(error);
	}
}

export const upload = new UploadStore();
