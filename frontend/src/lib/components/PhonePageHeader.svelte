<script lang="ts">
	import type { Snippet } from 'svelte';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import { t } from '#lib/i18n/index.svelte.js';
	import IconButton from './IconButton.svelte';

	type Props = {
		title: string;
		subtitle?: string;
		backHref: string;
		/** Runs before the back link is followed, and may go back in history instead. */
		onback?: (event: MouseEvent) => void;
		actions?: Snippet;
	};

	let { title, subtitle, backHref, onback, actions }: Props = $props();
</script>

<header class="phone-page-header" data-testid="phone-page-header">
	<IconButton
		icon={ChevronLeft}
		label={t('nav.back')}
		variant="plain"
		href={backHref}
		onclick={onback}
	/>
	<span class="text">
		<span class="title">{title}</span>
		{#if subtitle}
			<span class="subtitle">{subtitle}</span>
		{/if}
	</span>
	{#if actions}
		{@render actions()}
	{/if}
</header>

<style>
	.phone-page-header {
		position: sticky;
		top: 0;
		z-index: 10;
		display: flex;
		align-items: center;
		gap: 4px;
		height: 60px;
		padding: 0 4px;
		border-bottom: 1px solid var(--border);
		background: var(--surface);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		min-width: 0;
	}

	.title,
	.subtitle {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.title {
		color: var(--text);
		font: 700 16px/1.3 var(--font-body);
	}

	.subtitle {
		color: var(--text-muted);
		font: 400 12px/1.35 var(--font-body);
	}

	@media (min-width: 640px) {
		.phone-page-header {
			display: none;
		}
	}
</style>
