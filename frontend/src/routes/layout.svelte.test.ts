import { afterEach, describe, expect, it, vi } from 'vitest';
import { currentLocale, setLocale } from '#lib/i18n/index.svelte.js';
import { session } from '#lib/stores/session.svelte.js';
import { load } from './+layout';

vi.mock('$app/navigation', () => ({ goto: vi.fn(() => Promise.resolve()) }));

const summary = { pattern_count: 0, design_count: 0, to_review_count: 2 };

function backendFetch(
	sessionResponse: () => Promise<Response>,
	summaryResponse: () => Promise<Response> = () => Promise.resolve(Response.json(summary))
) {
	return vi.fn((request: Request) =>
		new URL(request.url).pathname === '/api/session' ? sessionResponse() : summaryResponse()
	);
}

function runLoad(
	fetch: ReturnType<typeof backendFetch>,
	depends = vi.fn(),
	url = new URL('http://hoopshelf.test/')
) {
	const untrack = <T>(read: () => T) => read();
	return load({ fetch, depends, url, untrack } as unknown as Parameters<typeof load>[0]);
}

function sessionAnswer(changes: { password_required: boolean; signed_in: boolean }) {
	return () =>
		Promise.resolve(
			Response.json({
				language: 'en',
				version: '1.0.0',
				password_source: changes.password_required ? 'env' : null,
				...changes
			})
		);
}

describe('root load', () => {
	afterEach(() => {
		setLocale('en');
		session.data = null;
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

	it('sends a browser that must sign in to the sign-in page, remembering the page', async () => {
		const fetch = backendFetch(sessionAnswer({ password_required: true, signed_in: false }));

		const answer = runLoad(fetch, vi.fn(), new URL('http://hoopshelf.test/patterns/1/review?x=1'));

		await expect(answer).rejects.toMatchObject({
			status: 307,
			location: '/sign-in?next=/patterns/1/review%3Fx%3D1'
		});
		expect(fetch).toHaveBeenCalledTimes(1);
	});

	it('shows the sign-in page without asking for the library', async () => {
		const fetch = backendFetch(sessionAnswer({ password_required: true, signed_in: false }));

		const data = await runLoad(fetch, vi.fn(), new URL('http://hoopshelf.test/sign-in?next=/'));

		expect(data).toEqual({ summary: null });
		expect(fetch).toHaveBeenCalledTimes(1);
	});

	it('loads the library for a signed-in browser', async () => {
		const fetch = backendFetch(sessionAnswer({ password_required: true, signed_in: true }));

		const data = await runLoad(fetch);

		expect(data).toEqual({ summary });
	});

	it('asks for the summary alongside the session once the browser is known to be in', async () => {
		await runLoad(backendFetch(sessionAnswer({ password_required: true, signed_in: true })));
		let answerSession!: () => void;
		const sessionAnswered = new Promise<void>((settled) => (answerSession = settled));
		const fetch = backendFetch(async () => {
			await sessionAnswered;
			return sessionAnswer({ password_required: true, signed_in: true })();
		});

		const data = runLoad(fetch);
		await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
		answerSession();

		await expect(data).resolves.toEqual({ summary });
	});

	it('still sends the browser to sign in when its session ended meanwhile', async () => {
		await runLoad(backendFetch(sessionAnswer({ password_required: true, signed_in: true })));
		const fetch = backendFetch(sessionAnswer({ password_required: true, signed_in: false }), () =>
			Promise.resolve(
				Response.json({ error: { code: 'sign_in_required', params: {} } }, { status: 401 })
			)
		);

		await expect(runLoad(fetch)).rejects.toMatchObject({
			status: 307,
			location: '/sign-in?next=/'
		});
	});
});
