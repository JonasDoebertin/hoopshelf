import { api } from '#lib/api/client.js';
import { session } from '#lib/stores/session.svelte.js';
import type { LayoutLoad } from './$types';

export const ssr = false;
export const prerender = false;

const keepDefaultLanguage = () => undefined;

export const load: LayoutLoad = async ({ fetch, depends }) => {
	depends('app:summary');
	const [, summary] = await Promise.all([
		session.load(fetch).catch(keepDefaultLanguage),
		api.GET('/api/library/summary', { fetch })
	]);
	return { summary: summary.data ?? null };
};
