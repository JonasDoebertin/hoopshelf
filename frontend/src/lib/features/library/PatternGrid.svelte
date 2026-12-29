<script lang="ts">
	import type { PatternSummary } from '#lib/api/patterns.js';
	import PatternCard from '#lib/components/PatternCard.svelte';
	import type { PatternSelection } from '#lib/stores/pattern-selection.svelte.js';
	import SkeletonCard from '#lib/components/SkeletonCard.svelte';

	type Props = {
		patterns: PatternSummary[] | null;
		/** The patterns shown are about to be replaced. */
		busy?: boolean;
		/** The next page is on its way. */
		loadingMore?: boolean;
		/** Set while patterns are picked instead of opened. */
		selection?: PatternSelection;
	};

	let { patterns, busy = false, loadingMore = false, selection }: Props = $props();

	const SKELETON_COUNT = 8;
	const MORE_SKELETON_COUNT = 4;
</script>

<ul class="pattern-grid" aria-busy={patterns === null || busy} data-testid="pattern-grid">
	{#if patterns === null}
		{#each { length: SKELETON_COUNT }, index (index)}
			<li><SkeletonCard /></li>
		{/each}
	{:else}
		{#each patterns as pattern (pattern.id)}
			<li>
				<PatternCard
					{pattern}
					selected={selection?.has(pattern.id)}
					onselect={selection && (() => selection.toggle(pattern))}
				/>
			</li>
		{/each}
		{#if loadingMore}
			{#each { length: MORE_SKELETON_COUNT }, index (index)}
				<li><SkeletonCard /></li>
			{/each}
		{/if}
	{/if}
</ul>

<style>
	.pattern-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.pattern-grid > li {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	.pattern-grid > li > :global(*) {
		flex: 1;
	}

	@media (min-width: 640px) {
		.pattern-grid {
			grid-template-columns: repeat(3, minmax(0, 1fr));
			gap: 20px;
		}
	}

	@media (min-width: 1200px) {
		.pattern-grid {
			grid-template-columns: repeat(4, minmax(0, 1fr));
			gap: 24px;
		}
	}

	@media (min-width: 1500px) {
		.pattern-grid {
			grid-template-columns: repeat(5, minmax(0, 1fr));
		}
	}
</style>
