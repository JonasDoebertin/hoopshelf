<script lang="ts">
	import Badge from './Badge.svelte';
	import { fittingTagCount } from './fitting-tags.js';

	type Props = { tags: string[] };

	let { tags }: Props = $props();

	const GAP = 6;

	let line = $state<HTMLElement>();
	let more = $state<HTMLElement>();
	let fitting = $state<number | null>(null);

	const shownCount = $derived(Math.min(fitting ?? tags.length, tags.length));
	const hiddenTags = $derived(tags.slice(shownCount));

	const widthOf = (element: Element) => element.getBoundingClientRect().width;

	function measure() {
		if (!line?.clientWidth || !more) return;
		fitting = fittingTagCount({
			widths: [...line.querySelectorAll('.tag')].map(widthOf),
			moreWidth: widthOf(more),
			gap: GAP,
			available: line.clientWidth
		});
	}

	/** The observer also reports the first size, before anything is painted. */
	$effect(() => {
		void tags;
		if (!line) return;
		const observer = new ResizeObserver(measure);
		observer.observe(line);
		void document.fonts.ready.then(measure);
		return () => observer.disconnect();
	});
</script>

<span class="fitting-tags" style:--gap="{GAP}px" bind:this={line}>
	{#each tags as tag, index (tag)}
		<span class="tag" class:only={shownCount === 1} class:left-out={index >= shownCount}>
			<Badge>{tag}</Badge>
		</span>
	{/each}
	{#if hiddenTags.length > 0}
		<span title={hiddenTags.join(', ')}><Badge>+{hiddenTags.length}</Badge></span>
	{/if}
	<span class="left-out" aria-hidden="true" bind:this={more}><Badge>+{tags.length}</Badge></span>
</span>

<style>
	.fitting-tags {
		position: relative;
		display: flex;
		gap: var(--gap);
		min-width: 0;
		overflow: hidden;
	}

	.tag {
		display: flex;
		flex-shrink: 0;
		max-width: 100%;
	}

	/* A single tag may still be longer than the line. */
	.only {
		flex-shrink: 1;
		min-width: 0;
	}

	.tag :global(.badge) {
		display: block;
		flex-shrink: 1;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	/* Out of sight but still there to be measured. */
	.left-out {
		position: absolute;
		visibility: hidden;
	}
</style>
