<script lang="ts">
	import { ApiFailure } from '#lib/api/failure.js';
	import { errorMessage } from '#lib/api/errors.js';
	import { refreshLibrary } from '#lib/api/refresh-library.js';
	import { currentLocale, FALLBACK_LOCALE, locales, t } from '#lib/i18n/index.svelte.js';
	import { session } from '#lib/stores/session.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import SettingsCard from './SettingsCard.svelte';

	/** `onsaved` runs once the server names the default categories in the new language. */
	let { onsaved }: { onsaved: () => void } = $props();

	const id = $props.id();

	/** The default language leads; the others follow in the order of their codes. */
	const options = [
		...locales.filter((locale) => locale.code === FALLBACK_LOCALE),
		...locales.filter((locale) => locale.code !== FALLBACK_LOCALE)
	];

	async function choose(code: string) {
		if (code === currentLocale()) return;
		try {
			await session.chooseLanguage(code);
			onsaved();
			void refreshLibrary();
		} catch (failure) {
			toasts.show(errorMessage(failure instanceof ApiFailure ? failure.body : undefined), {
				tone: 'danger'
			});
		}
	}
</script>

<SettingsCard section="language" title={t('settings.language.title')}>
	<div class="switch" role="radiogroup" aria-label={t('settings.language.title')}>
		{#each options as locale (locale.code)}
			<label class="option" class:selected={locale.code === currentLocale()} lang={locale.code}>
				<input
					class="choice-input"
					type="radio"
					name="{id}-language"
					value={locale.code}
					checked={locale.code === currentLocale()}
					onchange={() => void choose(locale.code)}
				/>
				{locale.name}
			</label>
		{/each}
	</div>
</SettingsCard>

<style>
	.switch {
		display: inline-flex;
		align-self: flex-start;
		gap: 2px;
		padding: 3px;
		border-radius: 10px;
		background: var(--surface-sunken);
	}

	.option {
		position: relative;
		display: inline-flex;
		align-items: center;
		height: 40px;
		padding: 0 22px;
		border-radius: 8px;
		color: var(--text-muted);
		font: 600 15px/1.3 var(--font-body);
		cursor: pointer;
	}

	.option:hover {
		color: var(--text);
	}

	.option.selected {
		background: var(--surface);
		color: var(--text);
	}

	.option:has(input:focus-visible) {
		outline: 2px solid var(--accent);
		outline-offset: 1px;
	}

	.choice-input {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		opacity: 0;
		cursor: pointer;
	}

	@media (max-width: 639px) {
		.switch {
			display: flex;
			align-self: stretch;
		}

		.option {
			flex: 1;
			justify-content: center;
			height: 44px;
		}
	}
</style>
