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

export const load: LayoutLoad = async ({ fetch, depends, url, untrack }) => {
	depends(LIBRARY_SUMMARY_DEPENDENCY);
	await session.load(fetch).catch(keepDefaultLanguage);
	if (session.mustSignIn) {
		const { pathname, search, hash } = untrack(() => url);
		if (isSignInPath(pathname)) return { summary: null };
		redirect(307, signInPath(`${pathname}${search}${hash}`));
	}
	const summary = await api.GET('/api/library/summary', { fetch }).catch(withoutSummary);
	return { summary: summary?.data ?? null };
};
