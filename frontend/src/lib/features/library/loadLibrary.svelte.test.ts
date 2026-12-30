import { describe, expect, it, vi } from 'vitest';
import { librarySort } from './librarySort.svelte.js';
import { loadLibrary } from './loadLibrary.js';

/** Never answers, and notes what was asked for. */
function pendingFetch() {
	const requests: Request[] = [];
	const fetch = vi.fn((request: Request) => {
		requests.push(request);
		return new Promise<Response>((_resolve, reject) =>
			request.signal.addEventListener('abort', () => reject(new Error('aborted')))
		);
	});
	return { requests, fetch: fetch as unknown as typeof globalThis.fetch };
}

const statusOf = (request: Request) => new URL(request.url).searchParams.get('status');

describe('loadLibrary', () => {
	it('aborts its requests when asked to', async () => {
		const { requests, fetch } = pendingFetch();

		const { firstPage, reviewMatches, cancelFirstPage } = loadLibrary(
			{ url: new URL('http://x/?q=fox'), fetch, depends: vi.fn() },
			'saved'
		);
		await vi.waitFor(() => expect(requests).toHaveLength(2));
		cancelFirstPage();

		expect(requests.every(({ signal }) => signal.aborted)).toBe(true);
		await expect(firstPage).resolves.toBeNull();
		await expect(reviewMatches).resolves.toBe(0);
	});

	it('counts the matches to review only for a search of the library', async () => {
		const load = async (address: string, status: 'saved' | 'to_review') => {
			const { requests, fetch } = pendingFetch();
			loadLibrary({ url: new URL(address), fetch, depends: vi.fn() }, status);
			await vi.waitFor(() => expect(requests).not.toHaveLength(0));
			return requests.map(statusOf);
		};

		expect(await load('http://x/?q=fox', 'saved')).toEqual(['saved', 'to_review']);
		expect(await load('http://x/?tag=gift', 'saved')).toEqual(['saved']);
		expect(await load('http://x/?q=fox', 'to_review')).toEqual(['to_review']);
	});

	it('asks for the sort order she chose last, not for one in the URL', () => {
		librarySort.choose('title_desc');

		const { listParams } = loadLibrary(
			{
				url: new URL('http://x/?sort=oldest'),
				fetch: pendingFetch().fetch,
				depends: vi.fn()
			},
			'saved'
		);

		expect(listParams).toEqual({ status: 'saved', sort: 'title_desc' });
	});
});
