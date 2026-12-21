<script lang="ts">
	import CircleDot from '@lucide/svelte/icons/circle-dot';
	import LibraryBig from '@lucide/svelte/icons/library-big';
	import Settings from '@lucide/svelte/icons/settings';
	import Upload from '@lucide/svelte/icons/upload';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { t } from '#lib/i18n/index.svelte.js';
	import { isCurrentSection } from '#lib/navigation.js';

	const tabs = $derived([
		{ href: resolve('/'), label: t('nav.library'), icon: LibraryBig },
		{ href: resolve('/to-review'), label: t('nav.toReview'), icon: CircleDot },
		{ href: resolve('/upload'), label: t('nav.upload'), icon: Upload },
		{
			href: resolve('/settings/[[section=settingsSection]]', {}),
			label: t('nav.settings'),
			icon: Settings
		}
	]);
</script>

<nav class="phone-tab-bar" data-testid="phone-tab-bar" aria-label={t('nav.main')}>
	{#each tabs as tab (tab.href)}
		<a
			class="tab"
			href={tab.href}
			aria-current={isCurrentSection(tab.href, page.url.pathname) ? 'page' : undefined}
		>
			<tab.icon size={22} aria-hidden="true" />
			<span class="label">{tab.label}</span>
		</a>
	{/each}
</nav>

<style>
	.phone-tab-bar {
		position: fixed;
		right: 0;
		bottom: 0;
		left: 0;
		z-index: 10;
		display: flex;
		height: calc(84px + env(safe-area-inset-bottom));
		padding: 8px 12px calc(26px + env(safe-area-inset-bottom));
		border-top: 1px solid var(--border);
		background: var(--surface);
	}

	.tab {
		display: flex;
		flex: 1;
		flex-direction: column;
		align-items: center;
		gap: 3px;
		min-width: 0;
		padding: 4px 0;
		border-radius: 10px;
		color: var(--text-muted);
		text-decoration: none;
	}

	.tab:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}

	.label {
		max-width: 100%;
		overflow: hidden;
		font: 500 12px/1.25 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.tab[aria-current='page'] {
		color: var(--accent);
	}

	.tab[aria-current='page'] .label {
		color: var(--accent-ink);
		font-weight: 700;
	}

	@media (min-width: 640px) {
		.phone-tab-bar {
			display: none;
		}
	}
</style>
