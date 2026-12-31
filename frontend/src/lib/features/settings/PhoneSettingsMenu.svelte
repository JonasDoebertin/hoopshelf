<script lang="ts">
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Lock from '@lucide/svelte/icons/lock';
	import { untrack } from 'svelte';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import type { About } from '#lib/api/about.js';
	import type { PasswordStatus } from '#lib/api/settings.js';
	import Toggle from '#lib/components/Toggle.svelte';
	import { currentLocale, locales, t } from '#lib/i18n/index.svelte.js';
	import type { AiForm } from './ai-form.svelte.js';
	import type { SettingsSection } from './sections.js';
	import { UpdateCheck } from './update-check.svelte.js';

	type Props = {
		preferredFormat: string;
		categoryCount: number;
		tagCount: number;
		password: PasswordStatus;
		ai: AiForm;
		about: About;
		updateCheckEnabled: boolean;
	};

	let { preferredFormat, categoryCount, tagCount, password, ai, about, updateCheckEnabled }: Props =
		$props();

	const updateCheck = new UpdateCheck();
	const updateAvailable = $derived(
		updateCheckEnabled && updateCheck.status?.state === 'update_available'
	);

	$effect(() => {
		if (updateCheckEnabled) untrack(() => void updateCheck.run());
	});

	const aiSection = resolve('/settings/[[section=settingsSection]]', { section: 'ai' });
	const aiHost = $derived.by(() => {
		try {
			return ai.stored.endpoint_url ? new URL(ai.stored.endpoint_url).host : null;
		} catch {
			return null;
		}
	});

	/** Switched on without an endpoint, AI needs one first: its page asks for it. */
	function switchAi(enabled: boolean) {
		void ai.setEnabled(enabled);
		if (enabled && !ai.stored.endpoint_url) void goto(aiSection);
	}

	type Row = { section: SettingsSection; label: string; value: string; locked?: boolean };

	const languageName = $derived(
		locales.find((locale) => locale.code === currentLocale())?.name ?? currentLocale()
	);

	const groups = $derived<{ label: string; rows: Row[] }[]>([
		{
			label: t('settings.menu.downloads'),
			rows: [
				{
					section: 'preferred-format',
					label: t('settings.preferredFormat.title'),
					value: preferredFormat
				}
			]
		},
		{
			label: t('settings.menu.library'),
			rows: [
				{
					section: 'categories',
					label: t('settings.categories.title'),
					value: String(categoryCount)
				},
				{ section: 'tags', label: t('settings.tags.title'), value: String(tagCount) },
				{ section: 'language', label: t('settings.language.title'), value: languageName }
			]
		},
		{
			label: t('settings.menu.security'),
			rows: [
				{
					section: 'password',
					label: t('settings.password.title'),
					value: password.locked_by_env
						? t('settings.password.lockedShort')
						: t(password.set ? 'settings.password.on' : 'settings.password.off'),
					locked: password.locked_by_env
				}
			]
		}
	]);
</script>

<div class="phone-settings-menu">
	<h1 class="title">{t('settings.title')}</h1>
	{#each groups as group (group.label)}
		<section class="group">
			<h2 class="group-label">{group.label}</h2>
			<ul class="rows">
				{#each group.rows as row (row.section)}
					<li>
						{#if row.locked}
							<div class="row">
								<span class="label">{row.label}</span>
								<span class="value">{row.value}</span>
								<Lock class="icon" size={18} aria-hidden="true" />
							</div>
						{:else}
							<a
								class="row"
								href={resolve('/settings/[[section=settingsSection]]', { section: row.section })}
							>
								<span class="label">{row.label}</span>
								<span class="value">{row.value}</span>
								<ChevronRight class="icon" size={18} aria-hidden="true" />
							</a>
						{/if}
					</li>
				{/each}
			</ul>
		</section>
	{/each}
	<section class="group">
		<h2 class="group-label">{t('settings.menu.ai')}</h2>
		<ul class="rows">
			<li class="switch-row">
				<Toggle label={t('settings.ai.toggleShort')} checked={ai.enabled} onchange={switchAi} />
				<p class="note">{t('settings.ai.text')}</p>
			</li>
			{#if ai.enabled}
				<li>
					<a class="row" href={aiSection}>
						<span class="label">{t('settings.ai.connection')}</span>
						<span class="value">{aiHost ?? t('settings.ai.notSetUp')}</span>
						<ChevronRight class="icon" size={18} aria-hidden="true" />
					</a>
				</li>
			{/if}
		</ul>
	</section>
	<section class="group">
		<ul class="rows">
			<li>
				<a
					class="row"
					href={resolve('/settings/[[section=settingsSection]]', { section: 'about' })}
				>
					<span class="label">{t('settings.about.title')}</span>
					<span class="value version">{about.version}</span>
					{#if updateAvailable}
						<span class="update-dot" aria-hidden="true"></span>
						<span class="visually-hidden">{t('settings.about.update.dot')}</span>
					{/if}
					<ChevronRight class="icon" size={18} aria-hidden="true" />
				</a>
			</li>
		</ul>
	</section>
</div>

<style>
	.phone-settings-menu {
		display: flex;
		flex-direction: column;
		gap: 18px;
		padding: 16px;
	}

	.title {
		margin: 0;
		color: var(--text);
		font: 700 28px/1.3 var(--font-heading);
	}

	.group {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.group-label {
		margin: 0;
		color: var(--text-muted);
		font: 700 13px/1.3 var(--font-body);
	}

	.rows {
		margin: 0;
		padding: 0;
		border: 1px solid var(--border);
		border-radius: 14px;
		background: var(--surface);
		list-style: none;
		overflow: hidden;
	}

	.rows li + li {
		border-top: 1px solid var(--border);
	}

	.row {
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 56px;
		padding: 0 14px;
		color: var(--text);
		text-decoration: none;
	}

	a.row:hover {
		background: var(--surface-sunken);
	}

	a.row:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}

	.switch-row {
		display: flex;
		flex-direction: column;
		gap: 8px;
		padding: 14px;
	}

	.switch-row :global(.toggle) {
		display: flex;
		width: 100%;
		margin: -8px 0;
	}

	.note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.45 var(--font-body);
	}

	.value {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.label {
		flex: 1;
		font: 400 15px/1.35 var(--font-body);
	}

	.value {
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.version {
		font: 400 13px/1.3 var(--font-mono);
	}

	.update-dot {
		flex-shrink: 0;
		width: 8px;
		height: 8px;
		border-radius: 50%;
		background: var(--accent);
	}

	.row :global(.icon) {
		flex-shrink: 0;
		color: var(--text-muted);
	}
</style>
