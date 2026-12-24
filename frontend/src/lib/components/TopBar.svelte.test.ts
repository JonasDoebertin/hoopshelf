import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import TopBar from './TopBar.svelte';

describe('TopBar', () => {
	beforeEach(async () => {
		await page.viewport(1440, 1024);
	});

	it('shows the number of patterns to review next to its entry', async () => {
		await render(TopBar, { toReviewCount: 3, onupload: () => {} });

		await expect.element(page.getByRole('link', { name: 'To review 3' })).toBeVisible();
	});

	it('shows no count when nothing waits for review', async () => {
		await render(TopBar, { toReviewCount: 0, onupload: () => {} });

		await expect.element(page.getByRole('link', { name: 'To review', exact: true })).toBeVisible();
		await expect.element(page.getByText('0', { exact: true })).not.toBeInTheDocument();
	});

	it('links to the library, the review list and the settings', async () => {
		await render(TopBar, { toReviewCount: 0, onupload: () => {} });

		await expect.element(page.getByRole('link', { name: 'Library' })).toHaveAttribute('href', '/');
		await expect
			.element(page.getByRole('link', { name: 'To review' }))
			.toHaveAttribute('href', '/to-review');
		await expect
			.element(page.getByRole('link', { name: 'Settings' }))
			.toHaveAttribute('href', '/settings');
	});

	it.each([1440, 640])('names the logo link to the library at %i px', async (width) => {
		await page.viewport(width, 1024);
		await render(TopBar, { toReviewCount: 0, onupload: () => {} });

		await expect
			.element(page.getByRole('link', { name: 'Hoopshelf, start page' }))
			.toHaveAttribute('href', '/');
	});

	it('hands the chosen ZIP to the upload', async () => {
		const onupload = vi.fn<(files: File[]) => void>();
		const { container } = await render(TopBar, { toReviewCount: 0, onupload });
		const input = container.querySelector<HTMLInputElement>('input[type="file"]');
		const zip = new File(['zip'], 'Herbstblaetter_2026.zip', { type: 'application/zip' });

		await expect.element(page.getByRole('button', { name: 'Upload' })).toBeVisible();
		expect(input?.accept).toBe('.zip,application/zip,application/x-zip-compressed');
		await page.elementLocator(input!).upload(zip);

		await expect
			.poll(() => onupload.mock.calls[0]?.[0].map((file) => file.name))
			.toEqual(['Herbstblaetter_2026.zip']);
	});
});
