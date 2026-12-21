<script lang="ts">
	import type { PatternSummary } from '#lib/api/patterns.js';
	import PatternRow from '#lib/components/PatternRow.svelte';

	type Props = {
		patterns: PatternSummary[] | null;
		/** The patterns shown are about to be replaced. */
		busy?: boolean;
		/** The next page is on its way. */
		loadingMore?: boolean;
	};

	let { patterns, busy = false, loadingMore = false }: Props = $props();

	const SKELETON_COUNT = 6;
	const MORE_SKELETON_COUNT = 2;
</script>

{#snippet skeletonRows(count: number)}
	{#each { length: count }, index (index)}
		<li class="skeleton-row" aria-hidden="true">
			<span class="thumb"></span>
			<span class="lines">
				<span class="line title"></span>
				<span class="line meta"></span>
			</span>
		</li>
	{/each}
{/snippet}

<ul class="pattern-list" aria-busy={patterns === null || busy} data-testid="pattern-list">
	{#if patterns === null}
		{@render skeletonRows(SKELETON_COUNT)}
	{:else}
		{#each patterns as pattern (pattern.id)}
			<li><PatternRow {pattern} /></li>
		{/each}
		{#if loadingMore}
			{@render skeletonRows(MORE_SKELETON_COUNT)}
		{/if}
	{/if}
</ul>

<style>
	.pattern-list {
		display: flex;
		flex-direction: column;
		gap: 10px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.skeleton-row {
		display: flex;
		align-items: center;
		gap: 16px;
		height: 88px;
		padding: 0 16px 0 10px;
		border: 1px solid var(--border);
		border-radius: var(--radius-md);
		background: var(--surface);
	}

	.thumb,
	.line {
		background: var(--surface-sunken);
		animation: pulse 1600ms ease-in-out infinite;
	}

	.thumb {
		width: 60px;
		height: 60px;
		border-radius: var(--radius-sm);
	}

	.lines {
		display: flex;
		flex-direction: column;
		gap: 10px;
	}

	.line {
		display: block;
		border-radius: 6px;
	}

	.title {
		width: 180px;
		height: 16px;
	}

	.meta {
		width: 120px;
		height: 12px;
	}

	@keyframes pulse {
		50% {
			opacity: 0.55;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.thumb,
		.line {
			animation: none;
		}
	}
</style>
