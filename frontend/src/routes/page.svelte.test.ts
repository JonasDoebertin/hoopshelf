import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Page from './+page.svelte';

function stubHealth(response: Response | Error) {
	const fetchStub = vi.fn<() => Promise<Response>>(() =>
		response instanceof Error ? Promise.reject(response) : Promise.resolve(response)
	);
	vi.stubGlobal('fetch', fetchStub);
	return fetchStub;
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
		const fetchStub = stubHealth(new TypeError('Failed to fetch'));
		await render(Page);
		await vi.waitFor(() => expect(fetchStub).toHaveBeenCalled());
		await Promise.allSettled(
			fetchStub.mock.results.map((result) => result.value as Promise<Response>)
		);

		await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent('Hoopshelf');
		await expect.element(page.getByText(/^Version/)).not.toBeInTheDocument();
	});
});
