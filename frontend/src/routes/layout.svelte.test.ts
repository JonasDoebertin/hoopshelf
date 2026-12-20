import { afterEach, describe, expect, it, vi } from 'vitest';
import { currentLocale, setLocale } from '#lib/i18n/index.svelte.js';
import { load } from './+layout';

const summary = { pattern_count: 0, design_count: 0, to_review_count: 2 };

function backendFetch(
	sessionResponse: () => Promise<Response>,
	summaryResponse: () => Promise<Response> = () => Promise.resolve(Response.json(summary))
) {
	return vi.fn((request: Request) =>
		new URL(request.url).pathname === '/api/session' ? sessionResponse() : summaryResponse()
	);
}

function runLoad(fetch: ReturnType<typeof backendFetch>, depends = vi.fn()) {
	return load({ fetch, depends } as unknown as Parameters<typeof load>[0]);
}

describe('root load', () => {
	afterEach(() => {
		setLocale('en');
	});

	it('applies the stored language and returns the library summary', async () => {
		const fetch = backendFetch(() =>
			Promise.resolve(
				Response.json({
					password_required: false,
					signed_in: true,
					language: 'de',
					version: '1.0.0'
				})
			)
		);

		const data = await runLoad(fetch);

		expect(currentLocale()).toBe('de');
		expect(data).toEqual({ summary });
		expect(fetch).toHaveBeenCalledTimes(2);
	});

	it('can be rerun after the library changes', async () => {
		const depends = vi.fn();

		await runLoad(
			backendFetch(() => Promise.reject(new TypeError('Failed to fetch'))),
			depends
		);

		expect(depends).toHaveBeenCalledWith('app:summary');
	});

	it('keeps the default language when the session cannot be loaded', async () => {
		const fetch = backendFetch(() => Promise.reject(new TypeError('Failed to fetch')));

		const data = await runLoad(fetch);

		expect(currentLocale()).toBe('en');
		expect(data).toEqual({ summary });
	});

	it('returns no summary when the summary request fails on the network', async () => {
		const fetch = backendFetch(
			() => Promise.resolve(Response.json({ language: 'de' })),
			() => Promise.reject(new TypeError('Failed to fetch'))
		);

		const data = await runLoad(fetch);

		expect(data).toEqual({ summary: null });
		expect(currentLocale()).toBe('de');
	});
});
