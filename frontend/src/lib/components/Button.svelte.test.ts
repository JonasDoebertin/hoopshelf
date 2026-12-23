import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { createRawSnippet } from 'svelte';
import Button from './Button.svelte';

const label = (text: string) => createRawSnippet(() => ({ render: () => `<span>${text}</span>` }));

describe('Button', () => {
	it('runs its click handler', async () => {
		const onclick = vi.fn();
		await render(Button, { children: label('Save'), onclick });

		await page.getByRole('button', { name: 'Save' }).click();

		expect(onclick).toHaveBeenCalledOnce();
	});

	it('is disabled and busy while loading', async () => {
		const onclick = vi.fn();
		await render(Button, { children: label('Saving…'), loading: true, onclick });

		const button = page.getByRole('button', { name: 'Saving…' });
		await expect.element(button).toBeDisabled();
		await expect.element(button).toHaveAttribute('aria-busy', 'true');
	});

	it('renders a link when it has an href', async () => {
		await render(Button, { children: label('Open pattern'), href: '/patterns/1' });

		await expect
			.element(page.getByRole('link', { name: 'Open pattern' }))
			.toHaveAttribute('href', '/patterns/1');
	});

	it('downloads under the name the server gives', async () => {
		await render(Button, { children: label('Original ZIP'), href: '/api/x', download: true });

		await expect
			.element(page.getByRole('link', { name: 'Original ZIP' }))
			.toHaveAttribute('download', '');
	});
});
