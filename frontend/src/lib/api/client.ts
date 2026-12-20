import { goto } from '$app/navigation';
import createClient, { type Middleware } from 'openapi-fetch';
import type { paths } from './schema';

const lateBoundFetch: typeof fetch = (input, init) => globalThis.fetch(input, init);

export const REQUEST_HEADER_NAME = 'X-Hoopshelf-Request';
export const REQUEST_HEADER_VALUE = '1';

const SIGN_IN_PATH = '/sign-in';

function isOnSignInPage(): boolean {
	const pathname = globalThis.location?.pathname ?? '';
	return pathname === SIGN_IN_PATH || pathname === `${SIGN_IN_PATH}/`;
}

export function redirectToSignIn(): void {
	if (globalThis.location && !isOnSignInPage()) {
		// eslint-disable-next-line svelte/no-navigation-without-resolve -- the sign-in route does not exist yet, so resolve() cannot type it
		void goto(SIGN_IN_PATH);
	}
}

const hoopshelfMiddleware: Middleware = {
	onRequest({ request }) {
		request.headers.set(REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE);
		return request;
	},
	onResponse({ response }) {
		if (response.status === 401) redirectToSignIn();
		return response;
	}
};

export const api = createClient<paths>({
	baseUrl: '',
	fetch: lateBoundFetch
});

api.use(hoopshelfMiddleware);
