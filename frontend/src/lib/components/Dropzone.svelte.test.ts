import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Dropzone from './Dropzone.svelte';

describe('Dropzone', () => {
	it('lets the person choose a ZIP with its button', async () => {
		const onfiles = vi.fn<(files: File[]) => void>();
		const { container } = await render(Dropzone, { onfiles });
		const input = container.querySelector<HTMLInputElement>('input[type="file"]');

		await expect.element(page.getByText('Drop a pattern ZIP here')).toBeVisible();
		await expect.element(page.getByText('One ZIP at a time')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Choose ZIP file' })).toBeVisible();
		await page.elementLocator(input!).upload(new File(['zip'], 'Herbstblaetter_2026.zip'));

		await expect
			.poll(() => onfiles.mock.calls[0]?.[0].map((file) => file.name))
			.toEqual(['Herbstblaetter_2026.zip']);
	});

	it('only invites the drop when it covers the window', async () => {
		await render(Dropzone, { variant: 'window' });

		await expect.element(page.getByText('Drop to add to your library')).toBeVisible();
		await expect.element(page.getByRole('button')).not.toBeInTheDocument();
	});
});
