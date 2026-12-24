<script lang="ts">
	import Search from '@lucide/svelte/icons/search';
	import Upload from '@lucide/svelte/icons/upload';
	import { resolve } from '$app/paths';
	import IconButton from '#lib/components/IconButton.svelte';
	import LogoLink from '#lib/components/LogoLink.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		onsearch?: () => void;
	};

	let { onsearch }: Props = $props();
</script>

<header class="phone-header" data-testid="phone-header">
	<LogoLink size="sm" />
	<span class="spacer"></span>
	{#if onsearch}
		<IconButton icon={Search} label={t('search.label')} variant="plain" onclick={onsearch} />
	{/if}
	<IconButton icon={Upload} label={t('nav.upload')} variant="accent" href={resolve('/upload')} />
</header>

<style>
	.phone-header {
		position: sticky;
		top: 0;
		z-index: 10;
		display: flex;
		align-items: center;
		gap: 4px;
		height: 60px;
		padding: 0 8px 0 16px;
		border-bottom: 1px solid var(--border);
		background: var(--surface);
	}

	.spacer {
		flex: 1;
	}

	@media (min-width: 640px) {
		.phone-header {
			display: none;
		}
	}
</style>
