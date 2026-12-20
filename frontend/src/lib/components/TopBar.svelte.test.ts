import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import TopBar from './TopBar.svelte';

describe('TopBar', () => {
	beforeEach(async () => {
		await page.viewport(1440, 1024);
	});

	it('shows the number of patterns to review next to its entry', async () => {
		await render(TopBar, { toReviewCount: 3 });

		await expect.element(page.getByRole('link', { name: 'To review 3' })).toBeVisible();
	});

	it('shows no count when nothing waits for review', async () => {
		await render(TopBar, { toReviewCount: 0 });

		await expect.element(page.getByRole('link', { name: 'To review', exact: true })).toBeVisible();
		await expect.element(page.getByText('0', { exact: true })).not.toBeInTheDocument();
	});

	it('links to the library, the review list, the settings and the upload', async () => {
		await render(TopBar, { toReviewCount: 0 });

		await expect.element(page.getByRole('link', { name: 'Library' })).toHaveAttribute('href', '/');
		await expect
			.element(page.getByRole('link', { name: 'To review' }))
			.toHaveAttribute('href', '/to-review');
		await expect
			.element(page.getByRole('link', { name: 'Settings' }))
			.toHaveAttribute('href', '/settings');
		await expect
			.element(page.getByRole('link', { name: 'Upload' }))
			.toHaveAttribute('href', '/upload');
	});
});
