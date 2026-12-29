<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		heading: string;
		/** How many rows are ticked, next to the heading. */
		count?: string;
		/** What the rows are: entries to read, checkboxes or the choices of one radio group. */
		role?: 'list' | 'group' | 'radiogroup';
		children: Snippet;
	};

	let { heading, count, role = 'list', children }: Props = $props();

	const id = $props.id();
	let rowsHeight = $state(0);
	let areaHeight = $state(0);
	const scrolls = $derived(rowsHeight > areaHeight + 1);
</script>

<div class="dialog-list">
	<h3 class="heading">
		<span id="{id}-heading">{heading}</span>
		{#if count}<span class="count">{count}</span>{/if}
	</h3>
	<div
		class="area"
		class:scrolls
		bind:clientHeight={areaHeight}
		tabindex={scrolls ? 0 : undefined}
		role={scrolls ? 'region' : undefined}
		aria-labelledby={scrolls ? `${id}-heading` : undefined}
	>
		<div class="rows" {role} aria-labelledby="{id}-heading" bind:clientHeight={rowsHeight}>
			{@render children()}
		</div>
	</div>
</div>

<style>
	.dialog-list {
		display: flex;
		flex-direction: column;
		gap: 8px;
		min-width: 0;
	}

	.heading {
		margin: 0;
		color: var(--text);
		font: 700 15px/1.3 var(--font-body);
	}

	.count {
		color: var(--text-muted);
		font-weight: 400;
	}

	.area {
		border-top: 1px solid var(--border);
	}

	.area:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	/*
	 * The cut-off sixth row and the scroll bar show that the list goes on. In a low window the
	 * whole dialog scrolls instead, so there is no scrolling area inside another.
	 */
	@media (min-width: 640px) and (min-height: 820px) {
		.area {
			max-height: 322px;
			overflow-y: auto;
			scrollbar-color: var(--border-input) transparent;
			scrollbar-width: thin;
		}

		.area.scrolls {
			border-bottom: 1px solid var(--border);
		}
	}
</style>
