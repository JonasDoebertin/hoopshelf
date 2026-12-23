<script lang="ts">
	import type { Snippet } from 'svelte';
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import CircleX from '@lucide/svelte/icons/circle-x';
	import Info from '@lucide/svelte/icons/info';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';

	type Props = {
		children: Snippet;
		tone?: 'info' | 'warning' | 'danger' | 'success';
		actionLabel?: string;
		actionHref?: string;
		onaction?: () => void;
		/** Where the icon sits against text that runs over several lines. */
		align?: 'center' | 'start';
		/** Announces itself; off when a live region around it announces it instead. */
		live?: boolean;
	};

	let {
		children,
		tone = 'info',
		actionLabel,
		actionHref,
		onaction,
		align = 'center',
		live = true
	}: Props = $props();

	const icons = { info: Info, warning: TriangleAlert, danger: CircleX, success: CircleCheck };
	const Icon = $derived(icons[tone]);
</script>

<div
	class="banner {tone}"
	class:start={align === 'start'}
	role={live ? (tone === 'danger' ? 'alert' : 'status') : undefined}
>
	<Icon class="icon" size={20} aria-hidden="true" />
	<p class="text">{@render children()}</p>
	{#if actionLabel && actionHref}
		<!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- callers pass resolved paths -->
		<a class="action touch-target" href={actionHref} onclick={onaction}>{actionLabel}</a>
	{:else if actionLabel && onaction}
		<button type="button" class="action touch-target" onclick={onaction}>{actionLabel}</button>
	{/if}
</div>

<style>
	.banner {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 12px 12px 12px 14px;
		border-radius: var(--radius-md);
		color: var(--tone);
		background: var(--tone-soft);
	}

	.banner.start {
		align-items: flex-start;
	}

	.info {
		--tone: var(--info);
		--tone-soft: var(--info-soft);
	}

	.warning {
		--tone: var(--warning);
		--tone-soft: var(--warning-soft);
	}

	.danger {
		--tone: var(--danger);
		--tone-soft: var(--danger-soft);
	}

	.success {
		--tone: var(--success);
		--tone-soft: var(--success-soft);
		--tone-ink: var(--accent-ink);
	}

	.banner :global(.icon) {
		flex-shrink: 0;
	}

	.text {
		flex: 1;
		margin: 0;
		color: var(--text);
		font: 400 14px/1.4 var(--font-body);
	}

	.action {
		flex-shrink: 0;
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--tone-ink, var(--tone));
		font: 700 14px/1.4 var(--font-body);
		text-decoration: none;
		cursor: pointer;
	}

	.action:hover {
		text-decoration: underline;
	}

	.action:focus-visible {
		outline: 2px solid currentColor;
		outline-offset: 2px;
		border-radius: 2px;
	}
</style>
