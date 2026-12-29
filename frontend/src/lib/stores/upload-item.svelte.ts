import type { components } from '#lib/api/schema.js';
import { AI_STEP } from '#lib/api/suggestions.js';
import type { UploadErrorBody } from '#lib/api/upload.js';

type JobOut = components['schemas']['JobOut'];
type UploadDuplicate = components['schemas']['UploadDuplicate'];

export type UploadPhase = 'waiting' | 'uploading' | 'processing' | 'ready' | 'duplicate' | 'failed';

export type ProgressSample = { at: number; sent: number };

const ESTIMATE_WINDOW_MS = 3000;
const ZIP_SUFFIX = '.zip';
const UNFINISHED_PHASES = new Set<UploadPhase>(['waiting', 'uploading', 'processing']);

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

export function failure(code: string): UploadErrorBody {
	return { code, params: {} };
}

export function isFinished(job: JobOut): boolean {
	return job.state === 'done' || job.state === 'failed';
}

/** Waiting for AI suggestions holds nothing back: the review shows them once they come. */
export function onlyAwaitsSuggestions(job: JobOut): boolean {
	return (
		job.state === 'running' &&
		job.pattern_id !== null &&
		job.result !== null &&
		job.steps.every(
			(step) => step.key === AI_STEP || step.state === 'done' || step.state === 'skipped'
		)
	);
}

let createdItems = 0;

/** One ZIP on its way into the library. */
export class UploadItem {
	readonly key = (createdItems += 1);
	readonly filename: string;
	/** Missing for an upload picked up again after the app was opened anew. */
	readonly file: File | null;

	phase = $state<UploadPhase>('waiting');
	sentBytes = $state(0);
	totalBytes = $state(0);
	secondsLeft = $state<number | null>(null);
	job = $state<JobOut | null>(null);
	/** The patterns that already came from this ZIP, and when it was uploaded first. */
	duplicate = $state<Pick<UploadDuplicate, 'existing' | 'uploaded_at'> | null>(null);
	error = $state<UploadErrorBody | null>(null);
	/** The pattern is ready while the AI service still thinks about its suggestions. */
	awaitsSuggestions = $state(false);

	#samples: ProgressSample[] = [];

	private constructor(filename: string, totalBytes: number, file: File | null) {
		this.filename = filename;
		this.totalBytes = totalBytes;
		this.file = file;
	}

	static ofFile(file: File): UploadItem {
		const item = new UploadItem(file.name, file.size, file);
		if (!file.name.toLowerCase().endsWith(ZIP_SUFFIX)) item.fail(failure('not_a_zip'));
		return item;
	}

	static ofJob(job: JobOut): UploadItem {
		return new UploadItem(job.filename ?? '', job.size_bytes ?? 0, null);
	}

	get unfinished(): boolean {
		return UNFINISHED_PHASES.has(this.phase);
	}

	/** The pattern this ZIP became or, for a duplicate, the first one it already was. */
	get patternId(): number | null {
		return this.duplicate?.existing[0]?.id ?? this.job?.pattern_id ?? null;
	}

	/** Processing that stopped early still leaves a pattern to review. */
	get newPatternId(): number | null {
		return this.phase === 'ready' || this.phase === 'failed' ? this.patternId : null;
	}

	beginTransfer(): void {
		this.phase = 'uploading';
		this.#samples = [{ at: Date.now(), sent: 0 }];
	}

	recordProgress(sent: number, total: number): void {
		const now = Date.now();
		this.sentBytes = sent;
		this.totalBytes = total;
		this.#samples = [
			...this.#samples.filter((sample) => sample.at >= now - ESTIMATE_WINDOW_MS),
			{ at: now, sent }
		];
		this.secondsLeft = estimateSecondsLeft(this.#samples, total) ?? this.secondsLeft;
	}

	fail({ code, params }: UploadErrorBody): void {
		this.error = { code, params };
		this.phase = 'failed';
	}
}
