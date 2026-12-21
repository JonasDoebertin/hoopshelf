import { error } from '@sveltejs/kit';
import { listCategories } from '#lib/api/editing.js';
import { getSettings } from '#lib/api/settings.js';
import { isSettingsSection } from '#lib/features/settings/sections.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params, fetch }) => {
	const section = params.section ?? null;
	if (section !== null && !isSettingsSection(section)) error(404, 'Not Found');
	const [settings, categories] = await Promise.all([getSettings(fetch), listCategories(fetch)]);
	return { section, settings, categories };
};
