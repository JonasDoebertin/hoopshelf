<script lang="ts">
	import { untrack } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import { afterNavigate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import type { About } from '#lib/api/about.js';
	import { type CategoryList, listTags, loadCategoryList, type TagOut } from '#lib/api/editing.js';
	import { getSettings, type Settings } from '#lib/api/settings.js';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { AiForm } from './ai-form.svelte.js';
	import AboutCard from './AboutCard.svelte';
	import AiCard from './AiCard.svelte';
	import CategoriesCard from './CategoriesCard.svelte';
	import LanguageCard from './LanguageCard.svelte';
	import PasswordCard from './PasswordCard.svelte';
	import PhoneSettingsMenu from './PhoneSettingsMenu.svelte';
	import PreferredFormatCard from './PreferredFormatCard.svelte';
	import TagsCard from './TagsCard.svelte';
	import { SETTINGS_SECTIONS, type SettingsSection } from './sections.js';

	type Props = {
		settings: Settings;
		categoryList: CategoryList;
		tags: TagOut[];
		about: About;
		/** The section in the URL; without one the phone shows the menu. */
		section: SettingsSection | null;
	};

	let { settings, categoryList, tags: loadedTags, about, section }: Props = $props();

	const phone = new MediaQuery('max-width: 639px');

	/**
	 * What the cards change stays here: the page's data is reloaded whenever the library counts
	 * are, which would otherwise bring back the values it was first loaded with.
	 */
	let preferredFormat = $state(untrack(() => settings.preferred_format));
	let password = $state(untrack(() => settings.password));
	let updateCheckEnabled = $state(untrack(() => settings.update_check_enabled));
	let categories = $state(untrack(() => categoryList.categories));
	let missingDefaults = $state(untrack(() => categoryList.missing_defaults));
	let tags = $state(untrack(() => loadedTags));
	const aiForm = new AiForm(untrack(() => settings.ai));

	const titles: Record<SettingsSection, string> = $derived({
		'preferred-format': t('settings.preferredFormat.title'),
		categories: t('settings.categories.title'),
		tags: t('settings.tags.title'),
		password: t('settings.password.title'),
		ai: t('settings.ai.title'),
		language: t('settings.language.title'),
		about: t('settings.about.title')
	});

	const currentSection = $derived(section ?? SETTINGS_SECTIONS[0]);
	const phoneSubtitle = $derived.by(() => {
		if (section === 'categories' && categories.length > 0) {
			return t('settings.categories.subtitle', { count: categories.length });
		}
		if (section === 'tags' && tags.length > 0) {
			return t('settings.tags.subtitle', { count: tags.length });
		}
		return t('settings.subtitle');
	});

	function shows(candidate: SettingsSection): boolean {
		return !phone.current || candidate === section;
	}

	/** Only the answer to the latest refresh counts; an older one may arrive after it. */
	let latestRefresh = 0;

	/** Another tab may have changed the settings while this one was hidden. */
	function refreshWhenShown() {
		if (document.visibilityState === 'visible') void refreshFromServer();
	}

	/** What she is typing, such as a password or a new category name, stays as it is. */
	async function refreshFromServer() {
		const refresh = ++latestRefresh;
		let next: Settings;
		let nextCategoryList: CategoryList;
		let nextTags: TagOut[];
		try {
			[next, nextCategoryList, nextTags] = await Promise.all([
				getSettings(fetch),
				loadCategoryList(fetch),
				listTags(fetch)
			]);
		} catch {
			return;
		}
		if (refresh !== latestRefresh) return;
		preferredFormat = next.preferred_format;
		password = next.password;
		updateCheckEnabled = next.update_check_enabled;
		categories = nextCategoryList.categories;
		missingDefaults = nextCategoryList.missing_defaults;
		tags = nextTags;
		void aiForm.refresh(next.ai);
	}

	afterNavigate(({ type }) => {
		if (phone.current || !section || type === 'popstate') return;
		document.getElementById(section)?.scrollIntoView({ block: 'start' });
	});
</script>

<svelte:document onvisibilitychange={refreshWhenShown} />

{#if phone.current && !section}
	<PhoneSettingsMenu
		{preferredFormat}
		categoryCount={categories.length}
		tagCount={tags.length}
		{password}
		ai={aiForm}
		{about}
		{updateCheckEnabled}
	/>
{:else}
	{#if phone.current && section}
		<PhonePageHeader
			title={titles[section]}
			subtitle={phoneSubtitle}
			backHref={resolve('/settings/[[section=settingsSection]]', {})}
		/>
		<h1 class="visually-hidden">{titles[section]}</h1>
	{/if}
	<div class="settings-page">
		<div class="side">
			<h1 class="title">{t('settings.title')}</h1>
			<nav aria-label={t('settings.sections')}>
				<ul class="nav-items">
					{#each SETTINGS_SECTIONS as candidate (candidate)}
						<li>
							<a
								class="nav-item"
								href={resolve('/settings/[[section=settingsSection]]', { section: candidate })}
								aria-current={candidate === currentSection ? 'location' : undefined}
							>
								{titles[candidate]}
							</a>
						</li>
					{/each}
				</ul>
			</nav>
		</div>
		<div class="cards">
			{#if shows('preferred-format')}
				<PreferredFormatCard bind:preferredFormat choices={settings.preferred_format_choices} />
			{/if}
			{#if shows('categories')}
				<CategoriesCard bind:categories bind:missingDefaults onchanged={refreshFromServer} />
			{/if}
			{#if shows('tags')}
				<TagsCard bind:tags onchanged={refreshFromServer} />
			{/if}
			{#if shows('password')}
				<PasswordCard bind:password />
			{/if}
			{#if shows('ai')}
				<AiCard form={aiForm} />
			{/if}
			{#if shows('language')}
				<LanguageCard onsaved={refreshFromServer} />
			{/if}
			{#if shows('about')}
				<AboutCard {about} bind:updateCheckEnabled />
			{/if}
		</div>
	</div>
{/if}

<style>
	.settings-page {
		display: grid;
		grid-template-columns: 240px minmax(0, 820px);
		justify-content: center;
		align-items: start;
		gap: 48px;
		padding: 40px 64px 64px;
	}

	.side {
		position: sticky;
		top: 112px;
	}

	.title {
		margin: 0 0 20px;
		color: var(--text);
		font: 700 36px/1.3 var(--font-heading);
	}

	.nav-items {
		display: flex;
		flex-direction: column;
		gap: 4px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.nav-item {
		display: flex;
		align-items: center;
		height: 44px;
		padding: 0 14px;
		border: 1px solid transparent;
		border-radius: 10px;
		color: var(--text-muted);
		font: 500 15px/1.3 var(--font-body);
		text-decoration: none;
	}

	.nav-item:hover {
		color: var(--text);
	}

	.nav-item[aria-current] {
		border-color: var(--border);
		background: var(--surface);
		color: var(--text);
		font-weight: 700;
	}

	.nav-item:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}

	.cards {
		display: flex;
		flex-direction: column;
		gap: 24px;
		min-width: 0;
	}

	@media (max-width: 1199px) {
		.settings-page {
			grid-template-columns: 200px minmax(0, 1fr);
			gap: 32px;
			padding: 32px;
		}

		.title {
			font-size: 32px;
		}
	}

	@media (max-width: 639px) {
		.settings-page {
			display: block;
			padding: 16px;
		}

		.side {
			display: none;
		}
	}
</style>
