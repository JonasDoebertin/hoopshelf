import { api } from '#lib/api/client.js';
import { updateSettings } from '#lib/api/settings.js';
import { currentLocale, setLocale } from '#lib/i18n/index.svelte.js';
import type { components } from '#lib/api/schema.js';

type SessionData = components['schemas']['SessionOut'];

class Session {
	data = $state<SessionData | null>(null);

	/** Counts language choices, so an answer that predates the latest one cannot undo it. */
	#languageChoices = 0;

	/** A password is active and this browser has not signed in. */
	get mustSignIn(): boolean {
		return Boolean(this.data?.password_required && !this.data.signed_in);
	}

	async load(fetch?: typeof globalThis.fetch): Promise<void> {
		const choicesBefore = this.#languageChoices;
		const { data } = await api.GET('/api/session', { fetch });
		if (!data) return;
		this.data = data;
		if (choicesBefore === this.#languageChoices) setLocale(data.language);
	}

	/** Switches the interface at once and stores the choice for every browser. */
	async chooseLanguage(code: string): Promise<void> {
		const choice = ++this.#languageChoices;
		const previous = currentLocale();
		setLocale(code);
		try {
			await updateSettings({ language: code });
		} catch (failure) {
			if (choice === this.#languageChoices) setLocale(previous);
			throw failure;
		}
	}
}

export const session = new Session();
