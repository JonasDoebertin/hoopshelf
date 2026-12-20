import { api } from '#lib/api/client.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import type { components } from '#lib/api/schema.js';

type SessionData = components['schemas']['SessionOut'];

class Session {
	data = $state<SessionData | null>(null);

	async load(): Promise<void> {
		const { data } = await api.GET('/api/session');
		if (data) {
			this.data = data;
			setLocale(data.language);
		}
	}
}

export const session = new Session();
