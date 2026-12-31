import { errorMessage } from '#lib/api/errors.js';
import { UploadFailure } from '#lib/api/upload.js';
import { t } from '#lib/i18n/index.svelte.js';

export type AdditionKind = 'photo' | 'file';

const PHOTO_NAME = /\.(jpe?g|png|webp|gif|bmp)$/i;
const ZIP_NAME = /\.zip$/i;

function failureText(failure: UploadFailure): string {
	if (failure.code === 'connection_lost') return t('upload.failure.connection_lost');
	return errorMessage({ error: failure });
}

/** Files the server would turn away anyway fail before a byte of them is sent. */
function refusal(file: File, kind: AdditionKind): string | null {
	if (kind === 'photo' && !PHOTO_NAME.test(file.name)) return t('error.photo_format_unsupported');
	if (kind === 'file' && ZIP_NAME.test(file.name)) return t('error.file_needs_upload');
	return null;
}

/** A photo or file on its way to a pattern, or one that could not be added. */
export class Addition {
	/** The part that has been sent, from 0 to 1. */
	fraction = $state(0);
	error = $state<string | null>(null);

	constructor(
		readonly id: number,
		readonly file: File,
		readonly kind: AdditionKind
	) {}

	reportProgress(sentBytes: number, totalBytes: number): void {
		this.fraction = totalBytes > 0 ? Math.min(sentBytes / totalBytes, 1) : 0;
	}
}

/** Sends the photos and files someone adds to a pattern, one after the other. */
export class PatternAdditions {
	#items = $state<Addition[]>([]);
	#nextId = 1;
	#send: (addition: Addition, signal: AbortSignal) => Promise<void>;
	#cancellation = new AbortController();
	#work: Promise<void> | null = null;

	/** `send` resolves once the pattern shows what was added. */
	constructor(send: (addition: Addition, signal: AbortSignal) => Promise<void>) {
		this.#send = send;
	}

	get running(): boolean {
		return this.#items.some(({ error }) => error === null);
	}

	get uploadingPhotos(): Addition[] {
		return this.#items.filter(({ kind, error }) => kind === 'photo' && error === null);
	}

	get failedPhotos(): Addition[] {
		return this.#items.filter(({ kind, error }) => kind === 'photo' && error !== null);
	}

	get files(): Addition[] {
		return this.#items.filter(({ kind }) => kind === 'file');
	}

	add(files: File[], kind: AdditionKind): void {
		for (const file of files) {
			const addition = new Addition(this.#nextId++, file, kind);
			addition.error = refusal(file, kind);
			this.#items.push(addition);
		}
		this.#work ??= this.#sendWaiting().finally(() => (this.#work = null));
	}

	dismiss(id: number): void {
		this.#remove(id);
	}

	/** Resolves once nothing is on its way, with the last reason why something was not added. */
	async settled(): Promise<string | null> {
		const failedBefore = this.#items.filter(({ error }) => error !== null);
		while (this.#work) await this.#work;
		const failed = this.#items.filter(
			(item) => item.error !== null && !failedBefore.includes(item)
		);
		return failed.at(-1)?.error ?? null;
	}

	cancel(): void {
		this.#cancellation.abort();
		this.#cancellation = new AbortController();
		this.#items = [];
	}

	async #sendWaiting(): Promise<void> {
		let next: Addition | undefined;
		while ((next = this.#items.find(({ error }) => error === null))) {
			const { signal } = this.#cancellation;
			try {
				await this.#send(next, signal);
				this.#remove(next.id);
			} catch (error) {
				if (signal.aborted) continue;
				next.error = failureText(
					error instanceof UploadFailure ? error : new UploadFailure('unknown')
				);
			}
		}
	}

	#remove(id: number): void {
		this.#items = this.#items.filter((item) => item.id !== id);
	}
}
