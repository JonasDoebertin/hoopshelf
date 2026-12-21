import { defineParams } from '@sveltejs/kit/params';
// The build loads this file with Node itself, so the import names the TypeScript file.
import { isSettingsSection } from './lib/features/settings/sections.ts';

export const params = defineParams({
	settingsSection: (param) => (isSettingsSection(param) ? param : undefined)
});
