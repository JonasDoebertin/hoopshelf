import { loadSettingsPage } from '#lib/features/settings/load.js';
import type { PageLoad } from './$types';

/** Reads no URL part, so moving between sections keeps the loaded settings. */
export const load: PageLoad = ({ fetch }) => loadSettingsPage(fetch);
