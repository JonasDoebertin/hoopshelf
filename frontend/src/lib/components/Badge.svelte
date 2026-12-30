<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { LucideIcon } from '@lucide/svelte';
	import CircleDot from '@lucide/svelte/icons/circle-dot';

	type Tone =
		'neutral' | 'accent' | 'no-format' | 'review' | 'success' | 'warning' | 'danger' | 'info';

	type Props = {
		children: Snippet;
		tone?: Tone;
		icon?: LucideIcon;
	};

	let { children, tone = 'neutral', icon }: Props = $props();

	const Icon = $derived(icon ?? (tone === 'review' ? CircleDot : undefined));
</script>

<span class="badge {tone}">
	{#if Icon}
		<Icon size={13} strokeWidth={2.5} aria-hidden="true" />
	{/if}
	{@render children()}
</span>

<style>
	.badge {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		gap: 5px;
		padding: 4px 10px;
		border-radius: var(--radius-pill);
		font: 600 13px/1.25 var(--font-body);
		white-space: nowrap;
	}

	.neutral {
		background: var(--surface-sunken);
		color: var(--text-muted);
	}

	.accent {
		padding: 3px 8px;
		background: var(--accent);
		color: var(--text-inverse);
		font: 600 12px/1.25 var(--font-mono);
	}

	/* As high as the pill of a format, so it can take its place. */
	.no-format {
		padding: 3px 8px;
		background: var(--surface-sunken);
		color: var(--text-muted);
		font-size: 12px;
	}

	.review {
		background: var(--secondary);
		color: var(--secondary-ink);
	}

	.success {
		background: var(--success-soft);
		color: var(--accent-ink);
	}

	.warning {
		background: var(--warning-soft);
		color: var(--warning);
	}

	.danger {
		background: var(--danger-soft);
		color: var(--danger);
	}

	.info {
		background: var(--info-soft);
		color: var(--info);
	}
</style>
