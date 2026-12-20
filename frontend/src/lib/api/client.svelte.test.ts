import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { goto } from '$app/navigation';
import { api, REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE } from './client';

vi.mock('$app/navigation', () => ({ goto: vi.fn(() => Promise.resolve()) }));

function stubFetch(status: number) {
	const fetchStub = vi.fn<(request: Request) => Promise<Response>>(() =>
		Promise.resolve(Response.json({}, { status }))
	);
	vi.stubGlobal('fetch', fetchStub);
	return fetchStub;
}

describe('api middleware', () => {
	beforeEach(() => {
		vi.mocked(goto).mockClear();
	});

	afterEach(() => {
		vi.unstubAllGlobals();
		history.replaceState(null, '', '/');
	});

	it('adds the request header to every request', async () => {
		const fetchStub = stubFetch(200);
		await api.GET('/api/session');
		await api.GET('/api/health');

		expect(fetchStub).toHaveBeenCalledTimes(2);
		for (const [request] of fetchStub.mock.calls) {
			expect(request.headers.get(REQUEST_HEADER_NAME)).toBe(REQUEST_HEADER_VALUE);
		}
	});

	it('sends the browser to the sign-in page on a 401', async () => {
		stubFetch(401);
		await api.GET('/api/session');

		expect(goto).toHaveBeenCalledWith('/sign-in');
	});

	it('does not redirect on other errors', async () => {
		stubFetch(500);
		await api.GET('/api/session');

		expect(goto).not.toHaveBeenCalled();
	});

	it.each(['/sign-in', '/sign-in/'])('does not redirect when already on %s', async (path) => {
		history.replaceState(null, '', path);
		stubFetch(401);
		await api.GET('/api/session');

		expect(goto).not.toHaveBeenCalled();
	});
});
