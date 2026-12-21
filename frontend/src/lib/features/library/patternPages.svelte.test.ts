import { describe, expect, it, vi } from 'vitest';
import type { PatternPage, PatternSummary } from '#lib/api/patterns.js';
import { MAX_PAGE_LIMIT, PatternPages } from './patternPages.svelte.js';

function pattern(id: number): PatternSummary {
	return {
		id,
		title: `Pattern ${id}`,
		status: 'saved',
		category: null,
		tags: [],
		design_count: 1,
		cover: null,
		formats: ['EXP'],
		preferred_format: 'EXP',
		has_preferred_format: true,
		created_at: '2026-12-18T10:00:00Z',
		match: null
	};
}

function page(ids: number[], total: number): PatternPage {
	return { items: ids.map(pattern), total };
}

function deferred<T>() {
	let resolve!: (value: T) => void;
	const promise = new Promise<T>((settle) => (resolve = settle));
	return { promise, resolve };
}

const ids = (pages: PatternPages) => pages.items?.map((item) => item.id);

describe('PatternPages', () => {
	it('shows the first page and appends the next one from where the list ends', async () => {
		const loadPage = vi.fn(() => Promise.resolve(page([3, 4], 4)));
		const pages = new PatternPages();

		await pages.start(Promise.resolve(page([1, 2], 4)), loadPage);
		expect(ids(pages)).toEqual([1, 2]);
		expect(pages.hasMore).toBe(true);

		await pages.loadMore();
		expect(loadPage).toHaveBeenCalledWith(2, undefined, expect.any(AbortSignal));
		expect(ids(pages)).toEqual([1, 2, 3, 4]);
		expect(pages.hasMore).toBe(false);
	});

	it('asks for the next page only once while it loads', async () => {
		const next = deferred<PatternPage>();
		const loadPage = vi.fn(() => next.promise);
		const pages = new PatternPages();
		await pages.start(Promise.resolve(page([1], 3)), loadPage);

		const first = pages.loadMore();
		const second = pages.loadMore();
		next.resolve(page([2], 3));
		await Promise.all([first, second]);

		expect(loadPage).toHaveBeenCalledTimes(1);
		expect(ids(pages)).toEqual([1, 2]);
	});

	it('drops a page that answers after the query changed', async () => {
		const late = deferred<PatternPage>();
		const pages = new PatternPages();
		await pages.start(Promise.resolve(page([1], 2)), () => late.promise);
		const loading = pages.loadMore();

		await pages.start(Promise.resolve(page([7], 1)), () => Promise.reject(new Error('unused')));
		late.resolve(page([2], 2));
		await loading;

		expect(ids(pages)).toEqual([7]);
		expect(pages.loadingMore).toBe(false);
	});

	it('drops a first page that answers after a newer query', async () => {
		const outdated = deferred<PatternPage | null>();
		const pages = new PatternPages();
		const starting = pages.start(outdated.promise, vi.fn());

		expect(await pages.start(Promise.resolve(page([5], 1)), vi.fn())).toBe(true);
		outdated.resolve(page([1, 2], 2));
		expect(await starting).toBe(false);

		expect(ids(pages)).toEqual([5]);
		expect(pages.loading).toBe(false);
	});

	it('keeps each pattern once when the library changed between two pages', async () => {
		const pages = new PatternPages();
		await pages.start(Promise.resolve(page([1, 2], 4)), () => Promise.resolve(page([2, 3, 4], 4)));

		await pages.loadMore();

		expect(ids(pages)).toEqual([1, 2, 3, 4]);
	});

	it('stops loading more after a page failed', async () => {
		const pages = new PatternPages();
		await pages.start(Promise.resolve(page([1], 2)), () => Promise.reject(new Error('offline')));

		await pages.loadMore();

		expect(pages.moreFailed).toBe(true);
		expect(pages.hasMore).toBe(false);
	});

	it('says so when the first page cannot be loaded', async () => {
		const pages = new PatternPages();

		await pages.start(Promise.resolve(null), vi.fn());

		expect(pages.failed).toBe(true);
	});

	it('keeps the patterns she scrolled through when the same query is refreshed', async () => {
		const range = (from: number, to: number) =>
			Array.from({ length: to - from }, (_, i) => from + i);
		const loadPage = vi.fn((offset: number, limit: number | undefined = 60) =>
			Promise.resolve(page(range(offset, Math.min(offset + limit, 500)), 500))
		);
		const pages = new PatternPages();
		await pages.start(Promise.resolve(page(range(0, 60), 500)), loadPage);
		const shownBefore = deferred<PatternPage>();

		const refreshing = pages.start(shownBefore.promise, loadPage, { keep: 320 });
		expect(ids(pages)).toHaveLength(60);
		shownBefore.resolve(page(range(0, 60), 500));
		await refreshing;

		expect(ids(pages)).toEqual(range(0, 320));
		expect(loadPage.mock.calls.map(([offset, limit]) => [offset, limit])).toEqual([
			[60, MAX_PAGE_LIMIT],
			[260, 60]
		]);
		expect(pages.loading).toBe(false);
	});

	it('shows the first page alone when loading the kept pages fails', async () => {
		const pages = new PatternPages();

		await pages.start(
			Promise.resolve(page([1, 2], 9)),
			() => Promise.reject(new Error('offline')),
			{
				keep: 6
			}
		);

		expect(ids(pages)).toEqual([1, 2]);
		expect(pages.hasMore).toBe(true);
	});

	it('aborts the requests of a query once a newer query replaces it', async () => {
		const signals: AbortSignal[] = [];
		const loadPage = vi.fn((_offset: number, _limit: number | undefined, signal: AbortSignal) => {
			signals.push(signal);
			return new Promise<PatternPage>(() => {});
		});
		const cancelFirstPage = vi.fn();
		const pages = new PatternPages();
		await pages.start(Promise.resolve(page([1, 2], 9)), loadPage, { cancelFirstPage });
		void pages.loadMore();

		void pages.start(new Promise(() => {}), loadPage, { cancelFirstPage: vi.fn() });

		expect(signals).toHaveLength(1);
		expect(signals[0].aborted).toBe(true);
		expect(cancelFirstPage).toHaveBeenCalledOnce();
		expect(pages.moreFailed).toBe(false);
	});

	it('keeps the first page it is asked to show again', async () => {
		const cancelFirstPage = vi.fn();
		const firstPage = Promise.resolve(page([1], 1));
		const pages = new PatternPages();

		await pages.start(firstPage, vi.fn(), { cancelFirstPage });
		await pages.start(firstPage, vi.fn(), { cancelFirstPage, keep: 1 });

		expect(cancelFirstPage).not.toHaveBeenCalled();
	});

	it('aborts its requests and drops their answers when she leaves the list', async () => {
		const next = deferred<PatternPage>();
		let signal: AbortSignal | undefined;
		const cancelFirstPage = vi.fn();
		const pages = new PatternPages();
		await pages.start(
			Promise.resolve(page([1], 2)),
			(_offset, _limit, requestSignal) => {
				signal = requestSignal;
				return next.promise;
			},
			{ cancelFirstPage }
		);
		const loading = pages.loadMore();

		pages.stop();
		next.resolve(page([2], 2));
		await loading;

		expect(signal?.aborted).toBe(true);
		expect(cancelFirstPage).toHaveBeenCalledOnce();
		expect(ids(pages)).toEqual([1]);
	});
});
