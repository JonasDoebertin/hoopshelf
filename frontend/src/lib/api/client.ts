import { goto } from '$app/navigation';
import createClient, { type Middleware } from 'openapi-fetch';
import { isSignInPath, signInPath } from '#lib/sign-in.js';
import type { paths } from './schema';

const lateBoundFetch: typeof fetch = (input, init) => globalThis.fetch(input, init);

export const REQUEST_HEADER_NAME = 'X-Hoopshelf-Request';
export const REQUEST_HEADER_VALUE = '1';

const SIGN_IN_REQUIRED = 'sign_in_required';

let pendingSignInRedirect: Promise<void> | null = null;

/**
 * Sends the browser to the sign-in page, which leads back to the current page afterwards.
 * Requests turned away together lead there once, and the sign-in page never sends to itself.
 */
export function redirectToSignIn(): void {
	const location = globalThis.location;
	if (!location || isSignInPath(location.pathname) || pendingSignInRedirect) return;
	const target = signInPath(`${location.pathname}${location.search}${location.hash}`);
	// eslint-disable-next-line svelte/no-navigation-without-resolve -- signInPath builds on the resolved sign-in route
	pendingSignInRedirect = goto(target, { replaceState: true, invalidateAll: true })
		.catch(() => undefined)
		.finally(() => {
			pendingSignInRedirect = null;
		});
}

async function errorCode(response: Response): Promise<string | undefined> {
	try {
		const body = (await response.clone().json()) as { error?: { code?: unknown } };
		return typeof body.error?.code === 'string' ? body.error.code : undefined;
	} catch {
		return undefined;
	}
}

const hoopshelfMiddleware: Middleware = {
	onRequest({ request }) {
		request.headers.set(REQUEST_HEADER_NAME, REQUEST_HEADER_VALUE);
		return request;
	},
	async onResponse({ response }) {
		if (response.status === 401 && (await errorCode(response)) === SIGN_IN_REQUIRED) {
			redirectToSignIn();
		}
		return response;
	}
};

export const api = createClient<paths>({
	baseUrl: '',
	fetch: lateBoundFetch
});

api.use(hoopshelfMiddleware);
