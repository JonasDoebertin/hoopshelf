import { describe, expect, it, vi } from 'vitest';
import { librarySort } from './librarySort.svelte.js';
import { loadLibrary } from './loadLibrary.js';

describe('loadLibrary', () => {
	it('aborts the request of the first page when asked to', async () => {
		const requests: Request[] = [];
		const fetch = vi.fn((request: Request) => {
			requests.push(request);
			return new Promise<Response>((_resolve, reject) =>
				request.signal.addEventListener('abort', () => reject(new Error('aborted')))
			);
		});

		const { firstPage, cancelFirstPage } = loadLibrary({
			url: new URL('http://x/?q=fox'),
			fetch: fetch as unknown as typeof globalThis.fetch,
			depends: vi.fn()
		});
		await vi.waitFor(() => expect(requests).toHaveLength(1));
		cancelFirstPage();

		expect(requests[0].signal.aborted).toBe(true);
		await expect(firstPage).resolves.toBeNull();
	});

	it('asks for the sort order she chose last, not for one in the URL', () => {
		librarySort.choose('title_desc');

		const { listParams } = loadLibrary({
			url: new URL('http://x/?sort=oldest'),
			fetch: vi.fn(() => new Promise<Response>(() => {})),
			depends: vi.fn()
		});

		expect(listParams).toEqual({ sort: 'title_desc' });
	});
});
