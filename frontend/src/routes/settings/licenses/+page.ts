import { listLicenses } from '#lib/api/about.js';
import { loadSettingsPage } from '#lib/features/settings/load.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
	const [settingsPage, licenses] = await Promise.all([
		loadSettingsPage(fetch),
		listLicenses(fetch)
	]);
	return { ...settingsPage, licenses };
};
