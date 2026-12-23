import { defineParams } from '@sveltejs/kit/params';
// The build loads this file with Node itself, so the import names the TypeScript file.
import { isSettingsSection } from './lib/features/settings/sections.ts';

export const params = defineParams({
	integer: (param) => {
		const value = Number(param);
		return /^(0|[1-9]\d*)$/.test(param) && Number.isSafeInteger(value) ? value : undefined;
	},
	settingsSection: (param) => (isSettingsSection(param) ? param : undefined)
});
