import { redirectToSignIn, REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE } from './client.js';
import type { PatternDetail } from './patterns.js';
import type { components } from './schema.js';

export type UploadAnswer =
	components['schemas']['UploadAccepted'] | components['schemas']['UploadDuplicate'];

export type UploadErrorBody = {
	code: string;
	params: Record<string, unknown>;
};

export class UploadFailure extends Error implements UploadErrorBody {
	constructor(
		readonly code: string,
		readonly params: Record<string, unknown> = {}
	) {
		super(code);
		this.name = 'UploadFailure';
	}
}

const UNAUTHORIZED = 401;

export function connectionLost(): UploadFailure {
	return new UploadFailure('connection_lost');
}

export function hasErrorCode(body: unknown): boolean {
	return isErrorBody((body as { error?: unknown } | null)?.error);
}

function isErrorBody(value: unknown): value is UploadErrorBody {
	return (
		typeof value === 'object' &&
		value !== null &&
		typeof (value as UploadErrorBody).code === 'string' &&
		typeof (value as UploadErrorBody).params === 'object'
	);
}

export function failureFromErrorBody(body: unknown): UploadFailure {
	const error = (body as { error?: unknown } | null)?.error;
	return isErrorBody(error)
		? new UploadFailure(error.code, error.params ?? {})
		: new UploadFailure('unknown');
}

function isSuccess(status: number): boolean {
	return status >= 200 && status < 300;
}

type SendOptions = {
	contentType: string;
	onProgress: (sentBytes: number, totalBytes: number) => void;
	signal?: AbortSignal;
};

/** Sends a file as the body of a request that reports its progress, which `fetch` does not. */
function sendFile<Answer>(
	url: string,
	file: File,
	{ contentType, onProgress, signal }: SendOptions
): Promise<Answer> {
	return new Promise((resolve, reject) => {
		if (signal?.aborted) {
			reject(connectionLost());
			return;
		}
		const request = new XMLHttpRequest();
		const rejectAsLost = () => reject(connectionLost());
		const abort = () => request.abort();

		request.open('POST', url);
		request.setRequestHeader(REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE);
		request.setRequestHeader('Content-Type', contentType);
		request.responseType = 'json';
		request.upload.onprogress = (event) => {
			onProgress(event.loaded, event.lengthComputable ? event.total : file.size);
		};
		request.onload = () => {
			signal?.removeEventListener('abort', abort);
			if (isSuccess(request.status) && request.response) {
				resolve(request.response as Answer);
				return;
			}
			if (request.status === UNAUTHORIZED) redirectToSignIn();
			reject(failureFromErrorBody(request.response));
		};
		request.onerror = rejectAsLost;
		request.onabort = rejectAsLost;
		request.ontimeout = rejectAsLost;
		signal?.addEventListener('abort', abort, { once: true });
		request.send(file);
	});
}

export function uploadZip(
	file: File,
	onProgress: (sentBytes: number, totalBytes: number) => void,
	signal?: AbortSignal
): Promise<UploadAnswer> {
	return sendFile(`/api/uploads?filename=${encodeURIComponent(file.name)}`, file, {
		contentType: 'application/zip',
		onProgress,
		signal
	});
}

export type PatternFileOptions = {
	/** Refuses every file that is not a photo. */
	onlyPhotos: boolean;
	onProgress: (sentBytes: number, totalBytes: number) => void;
	signal?: AbortSignal;
};

/** Adds a file to a pattern; a picture becomes one of its photos. */
export function addPatternFile(
	patternId: number,
	file: File,
	{ onlyPhotos, onProgress, signal }: PatternFileOptions
): Promise<PatternDetail> {
	const query = new URLSearchParams({ filename: file.name, only_photos: String(onlyPhotos) });
	return sendFile(`/api/patterns/${patternId}/files?${query}`, file, {
		contentType: 'application/octet-stream',
		onProgress,
		signal
	});
}
