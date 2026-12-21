import { redirect } from '@sveltejs/kit';
import { api } from '#lib/api/client.js';
import { LIBRARY_SUMMARY_DEPENDENCY } from '#lib/api/dependencies.js';
import { isSignInPath, signInPath } from '#lib/sign-in.js';
import { session } from '#lib/stores/session.svelte.js';
import type { LayoutLoad } from './$types';

export const ssr = false;
export const prerender = false;

const keepDefaultLanguage = () => undefined;
const withoutSummary = () => null;

function requestSummary(fetch: typeof globalThis.fetch) {
	return api
		.GET('/api/library/summary', { fetch })
		.then((answer) => answer.data ?? null)
		.catch(withoutSummary);
}

/**
 * Loads the session, and with it the library summary. A browser known to be let in asks for
 * both at once; any other one learns from the session first whether it must sign in.
 */
export const load: LayoutLoad = async ({ fetch, depends, url, untrack }) => {
	depends(LIBRARY_SUMMARY_DEPENDENCY);
	const knownToBeLetIn = session.data !== null && !session.mustSignIn;
	const earlySummary = knownToBeLetIn ? requestSummary(fetch) : null;
	await session.load(fetch).catch(keepDefaultLanguage);
	if (session.mustSignIn) {
		const { pathname, search, hash } = untrack(() => url);
		if (isSignInPath(pathname)) return { summary: null };
		redirect(307, signInPath(`${pathname}${search}${hash}`));
	}
	return { summary: await (earlySummary ?? requestSummary(fetch)) };
};
