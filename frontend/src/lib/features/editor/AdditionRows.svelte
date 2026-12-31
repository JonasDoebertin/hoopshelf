<script lang="ts">
	import FileUploadRow from '#lib/components/FileUploadRow.svelte';
	import type { Addition, PatternAdditions } from '#lib/stores/pattern-additions.svelte.js';

	type Props = {
		additions: PatternAdditions;
		items: Addition[];
		/** Set around the rows as a card of their own. */
		bordered?: boolean;
	};

	let { additions, items, bordered = false }: Props = $props();
</script>

<!-- The empty region stays, so a screen reader announces the first failure in it. -->
<div class={['addition-rows', { bordered, empty: items.length === 0 }]} role="status">
	{#each items as { id, file, fraction, error } (id)}
		<FileUploadRow
			fileName={file.name}
			{fraction}
			{error}
			ondismiss={() => additions.dismiss(id)}
		/>
	{/each}
</div>

<style>
	.addition-rows {
		display: flex;
		flex-direction: column;
	}

	.empty {
		position: absolute;
	}

	.bordered:not(.empty) {
		padding: 6px;
		border: 1px solid var(--border);
		border-radius: 14px;
		background: var(--surface);
	}
</style>
