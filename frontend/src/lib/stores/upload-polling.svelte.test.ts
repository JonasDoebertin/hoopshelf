import { afterEach, describe, expect, it, vi } from 'vitest';
import { UploadFailure } from '#lib/api/upload.js';
import { fetchUploadJob } from './upload.svelte.js';

describe('fetchUploadJob', () => {
	afterEach(() => {
		vi.unstubAllGlobals();
	});

	it('rejects with the named reason when the server gives one', async () => {
		vi.stubGlobal(
			'fetch',
			vi.fn(() =>
				Promise.resolve(
					Response.json({ error: { code: 'job_not_found', params: {} } }, { status: 404 })
				)
			)
		);

		await expect(fetchUploadJob('job-1')).rejects.toBeInstanceOf(UploadFailure);
	});

	it('rejects with a retryable error when a proxy answers with a page', async () => {
		vi.stubGlobal(
			'fetch',
			vi.fn(() => Promise.resolve(new Response('<h1>Bad Gateway</h1>', { status: 502 })))
		);

		const answer = fetchUploadJob('job-1');

		await expect(answer).rejects.toThrow('502');
		await expect(answer).rejects.not.toBeInstanceOf(UploadFailure);
	});
});
