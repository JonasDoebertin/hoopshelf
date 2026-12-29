<script lang="ts">
	import type { Snippet } from 'svelte';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import { t } from '#lib/i18n/index.svelte.js';
	import IconButton from './IconButton.svelte';

	type Props = {
		title?: string;
		subtitle?: string;
		/** Without it the back arrow is a button that only runs `onback`. */
		backHref?: string;
		/** Names the page the back link leads to, next to its arrow. */
		backLabel?: string;
		/** Runs before the back link is followed, and may go back in history instead. */
		onback?: (event: MouseEvent) => void;
		actions?: Snippet;
	};

	let { title, subtitle, backHref, backLabel, onback, actions }: Props = $props();
</script>

<header class="phone-page-header" data-testid="phone-page-header">
	{#if backLabel && backHref}
		<!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- callers pass resolved paths -->
		<a class="back-link" href={backHref} onclick={onback}>
			<ChevronLeft size={20} aria-hidden="true" />
			{backLabel}
		</a>
	{:else if backHref}
		<IconButton
			icon={ChevronLeft}
			label={t('nav.back')}
			variant="plain"
			href={backHref}
			onclick={onback}
		/>
	{:else}
		<IconButton icon={ChevronLeft} label={t('nav.back')} variant="plain" onclick={onback} />
	{/if}
	<span class="text">
		{#if title}
			<span class="title">{title}</span>
		{/if}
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

	.back-link {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		min-height: 44px;
		padding: 0 8px 0 12px;
		border-radius: 10px;
		color: var(--accent-ink);
		font: 600 16px/1.3 var(--font-body);
		text-decoration: none;
	}

	.back-link:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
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
