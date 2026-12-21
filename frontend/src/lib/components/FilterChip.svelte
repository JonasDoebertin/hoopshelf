<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { LucideIcon } from '@lucide/svelte';

	type Props = {
		children: Snippet;
		active: boolean;
		icon?: LucideIcon;
		iconTone?: 'default' | 'warning';
		onclick: () => void;
	};

	let { children, active, icon: Icon, iconTone = 'default', onclick }: Props = $props();
</script>

<button type="button" class="filter-chip" class:active aria-pressed={active} {onclick}>
	{#if Icon}
		<Icon class="icon {iconTone}" size={15} aria-hidden="true" />
	{/if}
	{@render children()}
</button>

<style>
	.filter-chip {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		gap: 6px;
		height: 44px;
		padding: 0 14px;
		border: 1px solid var(--border-strong);
		border-radius: var(--radius-pill);
		background: var(--surface);
		color: var(--text);
		font: 600 14px/1 var(--font-body);
		white-space: nowrap;
		cursor: pointer;
	}

	.filter-chip:hover:not(.active) {
		background: var(--surface-sunken);
	}

	.filter-chip:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.active {
		border-color: transparent;
		background: var(--text);
		color: var(--text-inverse);
	}

	.filter-chip :global(.icon.warning) {
		color: var(--warning);
	}

	.active :global(.icon) {
		color: var(--text-inverse);
	}

	@media (min-width: 1200px) {
		.filter-chip {
			height: 40px;
		}
	}
</style>
