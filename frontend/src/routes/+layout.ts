import { api } from '#lib/api/client.js';
import { LIBRARY_SUMMARY_DEPENDENCY } from '#lib/api/dependencies.js';
import { session } from '#lib/stores/session.svelte.js';
import type { LayoutLoad } from './$types';

export const ssr = false;
export const prerender = false;

const keepDefaultLanguage = () => undefined;
const withoutSummary = () => null;

export const load: LayoutLoad = async ({ fetch, depends }) => {
	depends(LIBRARY_SUMMARY_DEPENDENCY);
	const [, summary] = await Promise.all([
		session.load(fetch).catch(keepDefaultLanguage),
		api.GET('/api/library/summary', { fetch }).catch(withoutSummary)
	]);
	return { summary: summary?.data ?? null };
};
