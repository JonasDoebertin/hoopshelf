import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { goto } from '$app/navigation';
import { api, REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE } from './client';

const pendingNavigation = vi.hoisted(() => ({ to: null as { url: URL } | null }));

vi.mock('$app/navigation', () => ({ goto: vi.fn(() => Promise.resolve()) }));
vi.mock('$app/state', () => ({ navigating: pendingNavigation }));

function errorAnswer(status: number, code: string) {
	return Response.json({ error: { code, params: {} } }, { status });
}

function stubFetch(answer: () => Response) {
	const fetchStub = vi.fn<(request: Request) => Promise<Response>>(() => Promise.resolve(answer()));
	vi.stubGlobal('fetch', fetchStub);
	return fetchStub;
}

const signInRequired = () => errorAnswer(401, 'sign_in_required');

describe('api middleware', () => {
	beforeEach(() => {
		vi.mocked(goto).mockReset();
		vi.mocked(goto).mockResolvedValue(undefined);
	});

	afterEach(() => {
		vi.unstubAllGlobals();
		history.replaceState(null, '', '/');
		pendingNavigation.to = null;
	});

	it('adds the request header to every request', async () => {
		const fetchStub = stubFetch(() => Response.json({}));
		await api.GET('/api/session');
		await api.GET('/api/health');

		expect(fetchStub).toHaveBeenCalledTimes(2);
		for (const [request] of fetchStub.mock.calls) {
			expect(request.headers.get(REQUEST_HEADER_NAME)).toBe(REQUEST_HEADER_VALUE);
		}
	});

	it('sends the browser to the sign-in page with the page she was on', async () => {
		history.replaceState(null, '', '/patterns/1/review');
		stubFetch(signInRequired);
		await api.GET('/api/library/summary');

		expect(goto).toHaveBeenCalledExactlyOnceWith('/sign-in?next=/patterns/1/review', {
			replace: true,
			refreshAll: true
		});
	});

	it('leads back to the page she was opening when its load is turned away', async () => {
		pendingNavigation.to = { url: new URL('/settings/language?from=menu', location.origin) };
		stubFetch(signInRequired);
		await api.GET('/api/settings');

		expect(goto).toHaveBeenCalledExactlyOnceWith('/sign-in?next=/settings/language%3Ffrom%3Dmenu', {
			replace: true,
			refreshAll: true
		});
	});

	it('does not redirect while the sign-in page is opening', async () => {
		pendingNavigation.to = { url: new URL('/sign-in?next=/', location.origin) };
		stubFetch(signInRequired);
		await api.GET('/api/library/summary');

		expect(goto).not.toHaveBeenCalled();
	});

	it('redirects once while several requests are turned away', async () => {
		let finishNavigation!: () => void;
		vi.mocked(goto).mockReturnValue(new Promise((settled) => (finishNavigation = settled)));
		stubFetch(signInRequired);
		await Promise.all([api.GET('/api/library/summary'), api.GET('/api/patterns')]);
		finishNavigation();

		expect(goto).toHaveBeenCalledTimes(1);
	});

	it('redirects again after an earlier redirect finished', async () => {
		stubFetch(signInRequired);
		await api.GET('/api/library/summary');
		await new Promise((settled) => setTimeout(settled));
		await api.GET('/api/library/summary');

		expect(goto).toHaveBeenCalledTimes(2);
	});

	it('leaves a wrong password to the sign-in form', async () => {
		stubFetch(() => errorAnswer(401, 'wrong_password'));
		await api.POST('/api/session', { body: { password: 'nope' } });

		expect(goto).not.toHaveBeenCalled();
	});

	it('does not redirect on other errors', async () => {
		stubFetch(() => errorAnswer(500, 'internal_error'));
		await api.GET('/api/session');

		expect(goto).not.toHaveBeenCalled();
	});

	it.each(['/sign-in', '/sign-in/'])('does not redirect when already on %s', async (path) => {
		history.replaceState(null, '', path);
		stubFetch(signInRequired);
		await api.GET('/api/library/summary');

		expect(goto).not.toHaveBeenCalled();
	});
});
