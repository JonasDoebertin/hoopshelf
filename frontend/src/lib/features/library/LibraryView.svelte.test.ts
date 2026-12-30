import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternPage, PatternSummary } from '#lib/api/patterns.js';
import LibraryView from './LibraryView.svelte';

vi.mock('#lib/api/editing.js', () => ({
	listCategories: vi.fn().mockResolvedValue([]),
	suggestTags: vi.fn().mockResolvedValue([])
}));

const summary = { pattern_count: 5, design_count: 38, to_review_count: 0 };

function renderReviewList(firstPage: PatternPage) {
	return render(LibraryView, {
		firstPage: Promise.resolve(firstPage),
		listParams: { status: 'to_review', sort: 'newest' },
		summary,
		reviewList: true
	});
}

function renderSearch(firstPage: PatternPage, reviewMatches: number) {
	return render(LibraryView, {
		firstPage: Promise.resolve(firstPage),
		listParams: { q: 'fern', status: 'saved', sort: 'newest' },
		reviewMatches: Promise.resolve(reviewMatches),
		summary
	});
}

const fern: PatternSummary = {
	id: 7,
	title: 'Fern Bookmark',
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

describe('LibraryView', () => {
	it('says there is nothing to review once every pattern is reviewed', async () => {
		await renderReviewList({ items: [], total: 0 });

		await expect.element(page.getByRole('heading', { name: 'Nothing to review' })).toBeVisible();
		await expect
			.element(page.getByText('New uploads wait here until you have checked them.'))
			.toBeVisible();
		await expect.element(page.getByText('No patterns found')).not.toBeInTheDocument();
		await expect
			.element(page.getByRole('link', { name: 'Show all patterns' }))
			.not.toBeInTheDocument();
	});

	it('counts the patterns of the review list, not the whole library', async () => {
		await renderReviewList({ items: [], total: 0 });

		await expect.element(page.getByText('0 patterns')).toBeVisible();
		await expect.element(page.getByText('5 patterns · 38 designs')).not.toBeInTheDocument();
	});

	it('points to more matches among the patterns to review', async () => {
		await renderSearch({ items: [fern], total: 1 }, 2);

		await expect
			.element(page.getByRole('link', { name: '2 more matches under To review' }))
			.toHaveAttribute('href', '/to-review');
	});

	it('does not speak of more matches when the library has none', async () => {
		await renderSearch({ items: [], total: 0 }, 1);

		await expect.element(page.getByRole('link', { name: '1 match under To review' })).toBeVisible();
	});

	it('leaves the note out when only the library has matches', async () => {
		await renderSearch({ items: [fern], total: 1 }, 0);

		await expect.element(page.getByText('Fern Bookmark')).toBeVisible();
		await expect.element(page.getByText(/under To review/)).not.toBeInTheDocument();
	});
});
