import { getLicense } from '#lib/api/about.js';
import { ApiFailure } from '#lib/api/failure.js';
import { loadSettingsPage } from '#lib/features/settings/load.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, params }) => {
	const [settingsPage, license] = await Promise.all([
		loadSettingsPage(fetch),
		getLicense(fetch, params.id).catch((failure: unknown) => {
			if (failure instanceof ApiFailure && failure.status === 404) return null;
			throw failure;
		})
	]);
	return { ...settingsPage, license };
};
