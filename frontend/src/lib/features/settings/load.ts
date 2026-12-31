import { getAbout } from '#lib/api/about.js';
import { listTags, loadCategoryList } from '#lib/api/editing.js';
import { getSettings } from '#lib/api/settings.js';

/** What the settings page shows, for every route that renders it. */
export async function loadSettingsPage(fetch: typeof globalThis.fetch) {
	const [settings, categoryList, tags, about] = await Promise.all([
		getSettings(fetch),
		loadCategoryList(fetch),
		listTags(fetch),
		getAbout(fetch)
	]);
	return { settings, categoryList, tags, about };
}
