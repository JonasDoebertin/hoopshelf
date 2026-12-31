/** The settings sections in page order, by the name their URL uses. */
export const SETTINGS_SECTIONS = [
	'preferred-format',
	'categories',
	'tags',
	'password',
	'ai',
	'language',
	'about'
] as const;

export type SettingsSection = (typeof SETTINGS_SECTIONS)[number];

export function isSettingsSection(name: string): name is SettingsSection {
	return (SETTINGS_SECTIONS as readonly string[]).includes(name);
}
