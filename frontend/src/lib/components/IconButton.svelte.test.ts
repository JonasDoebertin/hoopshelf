import Upload from '@lucide/svelte/icons/upload';
import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import IconButton from './IconButton.svelte';

describe('IconButton', () => {
	it('is a button named by its label', async () => {
		await render(IconButton, { icon: Upload, label: 'Upload', disabled: true });

		await expect.element(page.getByRole('button', { name: 'Upload' })).toBeDisabled();
	});

	it('becomes a link with an href and keeps the other attributes', async () => {
		await render(IconButton, {
			icon: Upload,
			label: 'Upload',
			href: '/upload',
			rel: 'external',
			'aria-describedby': 'upload-hint'
		});

		const link = page.getByRole('link', { name: 'Upload' });
		await expect.element(link).toHaveAttribute('href', '/upload');
		await expect.element(link).toHaveAttribute('rel', 'external');
		await expect.element(link).toHaveAttribute('aria-describedby', 'upload-hint');
	});

	it('downloads under the name the server gives', async () => {
		await render(IconButton, { icon: Upload, label: 'Download', href: '/api/x', download: true });

		await expect
			.element(page.getByRole('link', { name: 'Download' }))
			.toHaveAttribute('download', '');
	});
});
