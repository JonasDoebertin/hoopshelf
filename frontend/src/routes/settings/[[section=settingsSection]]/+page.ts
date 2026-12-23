import { getAbout } from '#lib/api/about.js';
import { listCategories } from '#lib/api/editing.js';
import { getSettings } from '#lib/api/settings.js';
import type { PageLoad } from './$types';

/** Reads no URL part, so moving between sections keeps the loaded settings. */
export const load: PageLoad = async ({ fetch }) => {
	const [settings, categories, about] = await Promise.all([
		getSettings(fetch),
		listCategories(fetch),
		getAbout(fetch)
	]);
	return { settings, categories, about };
};
