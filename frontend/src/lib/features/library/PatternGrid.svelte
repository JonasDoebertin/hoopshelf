<script lang="ts">
	import type { PatternSummary } from '#lib/api/patterns.js';
	import PatternCard from '#lib/components/PatternCard.svelte';
	import SkeletonCard from '#lib/components/SkeletonCard.svelte';

	type Props = {
		patterns: PatternSummary[] | null;
	};

	let { patterns }: Props = $props();

	const SKELETON_COUNT = 8;
</script>

<ul class="pattern-grid" aria-busy={patterns === null} data-testid="pattern-grid">
	{#if patterns === null}
		{#each { length: SKELETON_COUNT }, index (index)}
			<li><SkeletonCard /></li>
		{/each}
	{:else}
		{#each patterns as pattern (pattern.id)}
			<li><PatternCard {pattern} /></li>
		{/each}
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
