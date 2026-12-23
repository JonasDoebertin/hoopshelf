import { getAbout } from '#lib/api/about.js';
import { listCategories } from '#lib/api/editing.js';
import { getSettings } from '#lib/api/settings.js';

/** What the settings page shows, for every route that renders it. */
export async function loadSettingsPage(fetch: typeof globalThis.fetch) {
	const [settings, categories, about] = await Promise.all([
		getSettings(fetch),
		listCategories(fetch),
		getAbout(fetch)
	]);
	return { settings, categories, about };
}
