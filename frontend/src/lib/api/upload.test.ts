import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { goto } from '$app/navigation';
import { REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE } from './client.js';
import { uploadZip } from './upload.js';

vi.mock('$app/navigation', () => ({ goto: vi.fn(() => Promise.resolve()) }));

class FakeRequest {
	static last: FakeRequest;
	method = '';
	url = '';
	headers: Record<string, string> = {};
	body: unknown;
	status = 0;
	response: unknown = null;
	responseType = '';
	upload: { onprogress?: (event: Partial<ProgressEvent>) => void } = {};
	onload?: () => void;
	onerror?: () => void;
	onabort?: () => void;
	ontimeout?: () => void;

	constructor() {
		FakeRequest.last = this;
	}

	open(method: string, url: string) {
		this.method = method;
		this.url = url;
	}

	setRequestHeader(name: string, value: string) {
		this.headers[name] = value;
	}

	send(body: unknown) {
		this.body = body;
	}

	abort() {
		this.onabort?.();
	}

	answer(status: number, response: unknown) {
		this.status = status;
		this.response = response;
		this.onload?.();
	}
}

const file = new File(['zip'], 'Herbst & Blätter.zip');

describe('uploadZip', () => {
	beforeEach(() => {
		vi.stubGlobal('XMLHttpRequest', FakeRequest);
		vi.stubGlobal('location', { pathname: '/upload', search: '', hash: '' });
		vi.mocked(goto).mockClear();
	});

	afterEach(() => {
		vi.unstubAllGlobals();
	});

	it('posts the file with its name, the request header and the ZIP type', async () => {
		const answer = uploadZip(file, () => {});
		const request = FakeRequest.last;
		request.answer(202, { outcome: 'accepted', job: { id: 'job-1' } });

		await expect(answer).resolves.toEqual({ outcome: 'accepted', job: { id: 'job-1' } });
		expect(request.method).toBe('POST');
		expect(request.url).toBe('/api/uploads?filename=Herbst%20%26%20Bl%C3%A4tter.zip');
		expect(request.headers).toEqual({
			[REQUEST_HEADER_NAME]: REQUEST_HEADER_VALUE,
			'Content-Type': 'application/zip'
		});
		expect(request.body).toBe(file);
	});

	it('reports how much has been sent', () => {
		const onProgress = vi.fn();
		void uploadZip(file, onProgress);

		FakeRequest.last.upload.onprogress?.({ loaded: 10, total: 30, lengthComputable: true });

		expect(onProgress).toHaveBeenCalledWith(10, 30);
	});

	it('rejects with the code and params from the error body', async () => {
		const answer = uploadZip(file, () => {});
		FakeRequest.last.answer(413, {
			error: { code: 'upload_too_large', params: { max_mb: 1 } }
		});

		await expect(answer).rejects.toMatchObject({ code: 'upload_too_large', params: { max_mb: 1 } });
	});

	it('sends the browser to the sign-in page on a 401', async () => {
		const answer = uploadZip(file, () => {});
		FakeRequest.last.answer(401, { error: { code: 'sign_in_required', params: {} } });

		await expect(answer).rejects.toMatchObject({ code: 'sign_in_required', params: {} });
		expect(goto).toHaveBeenCalledWith('/sign-in?next=/upload', {
			replaceState: true,
			invalidateAll: true
		});
	});

	it('rejects as a lost connection on a network error', async () => {
		const answer = uploadZip(file, () => {});
		FakeRequest.last.onerror?.();

		await expect(answer).rejects.toMatchObject({ code: 'connection_lost', params: {} });
	});

	it('aborts the request when the signal fires', async () => {
		const abort = new AbortController();
		const answer = uploadZip(file, () => {}, abort.signal);

		abort.abort();

		await expect(answer).rejects.toMatchObject({ code: 'connection_lost', params: {} });
	});
});
