import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternPage, PatternSummary } from '#lib/api/patterns.js';
import Page from './+page.svelte';

const invalidate = vi.hoisted(() => vi.fn(() => Promise.resolve()));

vi.mock('$app/navigation', () => ({
	invalidate,
	goto: vi.fn(),
	onNavigate: vi.fn(),
	snapshot: vi.fn()
}));
vi.mock('#lib/api/editing.js', () => ({
	listCategories: vi.fn().mockResolvedValue([]),
	suggestTags: vi.fn().mockResolvedValue([])
}));

type Summary = { pattern_count: number; design_count: number; to_review_count: number };

const foxInTheWoods: PatternSummary = {
	id: 3,
	title: 'Fox in the Woods',
	status: 'to_review',
	category: null,
	tags: [],
	design_count: 1,
	cover: null,
	formats: ['PES'],
	preferred_format: 'PES',
	has_preferred_format: true,
	created_at: '2026-12-18T10:00:00Z',
	match: null
};

function renderLibrary(summary: Summary | null, firstPage: Promise<PatternPage | null>) {
	return render(Page, {
		data: { summary, firstPage, listParams: { sort: 'newest' } },
		params: {}
	} as never);
}

describe('library page', () => {
	it('invites the first upload when the library is empty', async () => {
		await renderLibrary(
			{ pattern_count: 0, design_count: 0, to_review_count: 0 },
			Promise.resolve({ items: [], total: 0 })
		);

		await expect.element(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
		await expect
			.element(page.getByRole('link', { name: 'Upload your first pattern' }))
			.toHaveAttribute('href', '/upload');
	});

	it('invites the first upload when the summary failed and the list is empty', async () => {
		await renderLibrary(null, Promise.resolve({ items: [], total: 0 }));

		await expect.element(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
		await expect.element(page.getByText('No patterns found')).not.toBeInTheDocument();
	});

	it('fills the grid with skeletons while the first page loads', async () => {
		const { container } = await renderLibrary(
			{ pattern_count: 2, design_count: 5, to_review_count: 0 },
			new Promise(() => {})
		);

		await expect.element(page.getByTestId('pattern-grid')).toHaveAttribute('aria-busy', 'true');
		expect(container.querySelectorAll('.skeleton-card').length).toBeGreaterThan(0);
		await expect
			.element(page.getByRole('heading', { name: 'No patterns yet' }))
			.not.toBeInTheDocument();
	});

	it('shows a card for each pattern', async () => {
		await renderLibrary(
			{ pattern_count: 1, design_count: 1, to_review_count: 1 },
			Promise.resolve({ items: [foxInTheWoods], total: 1 })
		);

		await expect
			.element(page.getByRole('link', { name: /Fox in the Woods/ }))
			.toHaveAttribute('href', '/patterns/3/review');
		await expect.element(page.getByTestId('pattern-grid')).toHaveAttribute('aria-busy', 'false');
	});

	it('says so when the patterns cannot be loaded and offers to try again', async () => {
		await renderLibrary(
			{ pattern_count: 1, design_count: 1, to_review_count: 0 },
			Promise.resolve(null)
		);

		const banner = page.getByRole('alert');
		await expect
			.element(banner.getByText('Couldn’t load this. Check the connection to your server.'))
			.toBeVisible();
		await banner.getByRole('button', { name: 'Try again' }).click();
		expect(invalidate).toHaveBeenCalledExactlyOnceWith('app:patterns');
	});
});
