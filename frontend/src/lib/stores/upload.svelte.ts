import { api } from '#lib/api/client.js';
import { refreshLibrary } from '#lib/api/refresh-library.js';
import type { components } from '#lib/api/schema.js';
import { AI_STEP } from '#lib/api/suggestions.js';
import {
	failureFromErrorBody,
	hasErrorCode,
	UploadFailure,
	uploadZip,
	type UploadErrorBody
} from '#lib/api/upload.js';
import { t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';

type JobOut = components['schemas']['JobOut'];
type PatternSummary = components['schemas']['PatternSummary'];

export type UploadPhase = 'idle' | 'uploading' | 'processing' | 'ready' | 'duplicate' | 'failed';

export type ProgressSample = { at: number; sent: number };

export type UploadDependencies = {
	uploadZip: typeof uploadZip;
	getJob: (jobId: string) => Promise<JobOut>;
	listJobs: () => Promise<JobOut[]>;
	refreshLibrary: () => Promise<unknown>;
};

const POLL_INTERVAL_MS = 500;
const ESTIMATE_WINDOW_MS = 3000;
const ZIP_SUFFIX = '.zip';
/** She deleted the pattern herself while its job ran; nothing failed. */
const DISCARDED = 'discarded';
/** The sign-in page takes over, and a job still running is picked up again afterwards. */
const SIGN_IN_REQUIRED = 'sign_in_required';

export function estimateSecondsLeft(samples: ProgressSample[], total: number): number | null {
	const latest = samples.at(-1);
	if (!latest) return null;
	const recent = samples.filter((sample) => sample.at >= latest.at - ESTIMATE_WINDOW_MS);
	const [oldest] = recent;
	const elapsedMs = latest.at - oldest.at;
	const sent = latest.sent - oldest.sent;
	if (recent.length < 2 || elapsedMs <= 0 || sent <= 0) return null;
	const bytesPerMs = sent / elapsedMs;
	return Math.ceil((total - latest.sent) / bytesPerMs / 1000);
}

function failure(code: string): UploadErrorBody {
	return { code, params: {} };
}

function isFinished(job: JobOut): boolean {
	return job.state === 'done' || job.state === 'failed';
}

/** Waiting for AI suggestions keeps nothing from her: the review shows them once they come. */
function onlyAwaitsSuggestions(job: JobOut): boolean {
	return (
		job.state === 'running' &&
		job.pattern_id !== null &&
		job.result !== null &&
		job.steps.every(
			(step) => step.key === AI_STEP || step.state === 'done' || step.state === 'skipped'
		)
	);
}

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

export class UploadStore {
	phase = $state<UploadPhase>('idle');
	filename = $state<string | null>(null);
	sentBytes = $state(0);
	totalBytes = $state(0);
	secondsLeft = $state<number | null>(null);
	job = $state<JobOut | null>(null);
	existing = $state<PatternSummary | null>(null);
	error = $state<UploadErrorBody | null>(null);
	/** The pattern is ready while the AI service still thinks about its suggestions. */
	awaitsSuggestions = $state(false);

	#dependencies: UploadDependencies;
	#run = 0;
	#samples: ProgressSample[] = [];
	#abort: AbortController | null = null;
	#pollTimer: ReturnType<typeof setTimeout> | undefined;

	constructor(dependencies: UploadDependencies = defaultDependencies) {
		this.#dependencies = dependencies;
	}

	get busy(): boolean {
		return this.phase === 'uploading' || this.phase === 'processing';
	}

	async start(files: File[]): Promise<void> {
		if (files.length === 0) return;
		if (this.busy) {
			toasts.show(t('upload.stillUploading'), { tone: 'warning' });
			return;
		}
		const run = this.#reset();
		if (files.length > 1) {
			this.#fail(failure('one_zip_at_a_time'));
			return;
		}
		const [file] = files;
		this.filename = file.name;
		if (!file.name.toLowerCase().endsWith(ZIP_SUFFIX)) {
			this.#fail(failure('not_a_zip'));
			return;
		}
		this.phase = 'uploading';
		this.totalBytes = file.size;
		this.#samples = [{ at: Date.now(), sent: 0 }];
		const abort = new AbortController();
		this.#abort = abort;
		try {
			const answer = await this.#dependencies.uploadZip(
				file,
				(sent, total) => {
					if (run === this.#run) this.#recordProgress(sent, total);
				},
				abort.signal
			);
			if (run !== this.#run) return;
			this.#abort = null;
			if (answer.outcome === 'duplicate_zip') {
				this.existing = answer.existing;
				this.phase = 'duplicate';
			} else {
				this.#follow(answer.job, run);
			}
		} catch (error) {
			if (run !== this.#run) return;
			this.#abort = null;
			this.#fail(error instanceof UploadFailure ? error : failure('connection_lost'));
		}
	}

	async resume(): Promise<void> {
		if (this.phase !== 'idle') return;
		const run = this.#run;
		let jobs: JobOut[];
		try {
			jobs = await this.#dependencies.listJobs();
		} catch {
			return;
		}
		const newest = jobs
			.filter((job) => job.kind === 'ingest' && !onlyAwaitsSuggestions(job))
			.at(-1);
		if (!newest || run !== this.#run || this.phase !== 'idle') return;
		this.filename = newest.filename;
		this.totalBytes = newest.size_bytes ?? 0;
		this.#follow(newest, run);
	}

	dismiss(): void {
		this.#reset();
	}

	/** She deleted the pattern elsewhere, so "Review now" would lead nowhere. */
	forgetPattern(patternId: number): void {
		if (this.phase === 'ready' && this.job?.pattern_id === patternId) this.#reset();
	}

	#reset(): number {
		this.#run += 1;
		clearTimeout(this.#pollTimer);
		this.#abort?.abort();
		this.#abort = null;
		this.#samples = [];
		this.phase = 'idle';
		this.filename = null;
		this.sentBytes = 0;
		this.totalBytes = 0;
		this.secondsLeft = null;
		this.job = null;
		this.existing = null;
		this.error = null;
		this.awaitsSuggestions = false;
		return this.#run;
	}

	#recordProgress(sent: number, total: number): void {
		const now = Date.now();
		this.sentBytes = sent;
		this.totalBytes = total;
		this.#samples = [
			...this.#samples.filter((sample) => sample.at >= now - ESTIMATE_WINDOW_MS),
			{ at: now, sent }
		];
		this.secondsLeft = estimateSecondsLeft(this.#samples, total) ?? this.secondsLeft;
	}

	#follow(job: JobOut, run: number): void {
		this.job = job;
		this.secondsLeft = null;
		if (!isFinished(job) && !onlyAwaitsSuggestions(job)) {
			this.phase = 'processing';
			this.#pollAgain(job.id, run);
			return;
		}
		if ((job.state === 'done' || onlyAwaitsSuggestions(job)) && job.pattern_id !== null) {
			this.phase = 'ready';
			this.awaitsSuggestions = onlyAwaitsSuggestions(job);
			if (this.awaitsSuggestions) this.#pollSuggestions(job.id, run);
		} else if (job.error?.code === DISCARDED) {
			this.#reset();
		} else {
			this.#fail(job.error ?? failure('internal_error'));
		}
		void this.#dependencies.refreshLibrary().catch(() => undefined);
	}

	#pollAgain(jobId: string, run: number): void {
		this.#pollTimer = setTimeout(() => void this.#poll(jobId, run), POLL_INTERVAL_MS);
	}

	#pollSuggestions(jobId: string, run: number): void {
		this.#pollTimer = setTimeout(() => void this.#checkSuggestions(jobId, run), POLL_INTERVAL_MS);
	}

	/** The pattern stays ready whatever happens here; only the wait for its suggestions ends. */
	async #checkSuggestions(jobId: string, run: number): Promise<void> {
		let job: JobOut;
		try {
			job = await this.#dependencies.getJob(jobId);
		} catch (error) {
			if (run !== this.#run) return;
			if (error instanceof UploadFailure) this.awaitsSuggestions = false;
			else this.#pollSuggestions(jobId, run);
			return;
		}
		if (run !== this.#run) return;
		if (job.error?.code === DISCARDED) {
			this.#reset();
			return;
		}
		this.job = job;
		this.awaitsSuggestions = onlyAwaitsSuggestions(job);
		if (this.awaitsSuggestions) this.#pollSuggestions(jobId, run);
	}

	async #poll(jobId: string, run: number): Promise<void> {
		let job: JobOut;
		try {
			job = await this.#dependencies.getJob(jobId);
		} catch (error) {
			if (run !== this.#run) return;
			if (error instanceof UploadFailure) {
				this.#fail(error);
			} else {
				this.#pollAgain(jobId, run);
			}
			return;
		}
		if (run === this.#run) this.#follow(job, run);
	}

	#fail({ code, params }: UploadErrorBody): void {
		if (code === SIGN_IN_REQUIRED) {
			this.#reset();
			toasts.show(t('error.sign_in_required'), { tone: 'danger' });
			return;
		}
		this.error = { code, params };
		this.phase = 'failed';
	}
}

export const upload = new UploadStore();
