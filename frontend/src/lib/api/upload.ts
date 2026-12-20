import { redirectToSignIn, REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE } from './client.js';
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

export function uploadZip(
	file: File,
	onProgress: (sentBytes: number, totalBytes: number) => void,
	signal?: AbortSignal
): Promise<UploadAnswer> {
	return new Promise((resolve, reject) => {
		if (signal?.aborted) {
			reject(connectionLost());
			return;
		}
		const request = new XMLHttpRequest();
		const rejectAsLost = () => reject(connectionLost());
		const abort = () => request.abort();

		request.open('POST', `/api/uploads?filename=${encodeURIComponent(file.name)}`);
		request.setRequestHeader(REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE);
		request.setRequestHeader('Content-Type', 'application/zip');
		request.responseType = 'json';
		request.upload.onprogress = (event) => {
			onProgress(event.loaded, event.lengthComputable ? event.total : file.size);
		};
		request.onload = () => {
			signal?.removeEventListener('abort', abort);
			if (isSuccess(request.status) && request.response) {
				resolve(request.response as UploadAnswer);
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
