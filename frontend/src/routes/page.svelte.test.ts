import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Page from './+page.svelte';

type Summary = { pattern_count: number; design_count: number; to_review_count: number };

function renderLibrary(summary: Summary | null) {
	return render(Page, { data: { summary }, params: {} } as never);
}

describe('library page', () => {
	it('invites the first upload when the library is empty', async () => {
		await renderLibrary({ pattern_count: 0, design_count: 0, to_review_count: 0 });

		await expect.element(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
		await expect
			.element(page.getByRole('link', { name: 'Upload your first pattern' }))
			.toHaveAttribute('href', '/upload');
	});

	it('shows no empty state once patterns exist', async () => {
		await renderLibrary({ pattern_count: 2, design_count: 5, to_review_count: 0 });

		await expect.element(page.getByRole('heading', { name: 'Library' })).toBeInTheDocument();
		await expect
			.element(page.getByRole('heading', { name: 'No patterns yet' }))
			.not.toBeInTheDocument();
	});
});
