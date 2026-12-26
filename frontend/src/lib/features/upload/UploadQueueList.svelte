<script lang="ts">
	import type { UploadItem } from '#lib/stores/upload-item.svelte.js';
	import UploadQueueRow from './UploadQueueRow.svelte';

	type Props = {
		items: UploadItem[];
		/** Keeps a long list inside its panel. The page scrolls instead where this is off. */
		scrolls?: boolean;
	};

	let { items, scrolls = false }: Props = $props();

	let height = $state(0);
	let contentHeight = $state(0);
	const overflows = $derived(scrolls && contentHeight > height);
</script>

<!-- Focus lets the keyboard scroll the list. -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<div
	class="list"
	class:scrolls
	class:overflows
	bind:clientHeight={height}
	tabindex={overflows ? 0 : undefined}
>
	<ul bind:clientHeight={contentHeight}>
		{#each items as item (item.key)}
			<li><UploadQueueRow {item} /></li>
		{/each}
	</ul>
</div>

<style>
	.scrolls {
		max-height: min(356px, 100dvh - 320px);
		overflow-y: auto;
		scrollbar-color: var(--border-input) transparent;
		scrollbar-width: thin;
	}

	.overflows {
		padding-inline-end: 10px;
		border-bottom: 1px solid var(--border);
	}

	.list:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	ul {
		margin: 0;
		padding: 0;
		list-style: none;
	}
</style>
