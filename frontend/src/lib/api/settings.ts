import { api } from './client.js';
import { dataOrFailure } from './failure.js';
import type { components } from './schema.js';

export type Settings = components['schemas']['SettingsOut'];
export type SettingsChanges = components['schemas']['SettingsPatch'];
export type PasswordStatus = components['schemas']['PasswordStatus'];
export type PreferredFormat = Settings['preferred_format'];

export function getSettings(fetch: typeof globalThis.fetch): Promise<Settings> {
	return dataOrFailure(api.GET('/api/settings', { fetch }));
}

export function updateSettings(changes: SettingsChanges): Promise<Settings> {
	return dataOrFailure(api.PATCH('/api/settings', { body: changes }));
}

/** Stores a new password; this browser stays signed in, every other one is signed out. */
export function setPassword(password: string): Promise<Settings> {
	return dataOrFailure(api.PUT('/api/settings/password', { body: { password } }));
}

export function removePassword(): Promise<Settings> {
	return dataOrFailure(api.DELETE('/api/settings/password'));
}

export type AiSettings = Settings['ai'];
export type AiChanges = components['schemas']['AiSettingsPatch'];
export type AiConnectionTest = components['schemas']['AiConnectionTestOut'];

/** Tries the given AI fields, filled up from the stored ones, without storing anything. */
export function testAiConnection(fields: AiChanges): Promise<AiConnectionTest> {
	return dataOrFailure(api.POST('/api/settings/ai/test', { body: fields }));
}
