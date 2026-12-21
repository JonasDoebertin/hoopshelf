import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternPage } from '#lib/api/patterns.js';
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
		fixedStatus: 'to_review'
	});
}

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
});
