import { describe, expect, it, vi } from 'vitest';
import type { PatternPage, PatternSummary } from '#lib/api/patterns.js';
import { PatternPages } from './patternPages.svelte.js';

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
		expect(loadPage).toHaveBeenCalledWith(2);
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

		await pages.start(Promise.resolve(page([5], 1)), vi.fn());
		outdated.resolve(page([1, 2], 2));
		await starting;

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
});
