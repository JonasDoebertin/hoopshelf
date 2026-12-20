import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Page from './+page.svelte';

function stubHealth(response: Response | Error) {
	vi.stubGlobal(
		'fetch',
		vi.fn(() => (response instanceof Error ? Promise.reject(response) : Promise.resolve(response)))
	);
}

describe('+page.svelte', () => {
	afterEach(() => {
		vi.unstubAllGlobals();
	});

	it('shows the backend version when the health check succeeds', async () => {
		stubHealth(Response.json({ status: 'ok', version: '1.2.3' }));
		await render(Page);

		await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent('Hoopshelf');
		await expect.element(page.getByText('Version 1.2.3')).toBeVisible();
	});

	it('shows the heading without a version when the request fails', async () => {
		stubHealth(new TypeError('Failed to fetch'));
		await render(Page);

		await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent('Hoopshelf');
		await expect.element(page.getByText(/^Version/)).not.toBeInTheDocument();
	});
});
