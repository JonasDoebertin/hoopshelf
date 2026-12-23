<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
	import { snapshot } from '$app/navigation';
	import { DetailPlace, type SavedDetailPlace } from '#lib/features/detail/detail-place.svelte.js';
	import PatternDetailView from '#lib/features/detail/PatternDetailView.svelte';
	import PhoneDetailView from '#lib/features/detail/PhoneDetailView.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const phone = new MediaQuery('max-width: 639px');
	const patternId = $derived(data.pattern.id);
	/** A new pattern starts at its first tab; the same one keeps her place when the screen turns. */
	const place = $derived.by(() => {
		void patternId;
		return new DetailPlace();
	});

	snapshot<SavedDetailPlace>({
		id: 'pattern-place',
		capture: () => place.save(),
		restore: (saved) => place.restore(saved)
	});
</script>

{#key patternId}
	{#if phone.current}
		<PhoneDetailView
			pattern={data.pattern}
			bind:section={place.section}
			bind:query={place.designQuery}
		/>
	{:else}
		<PatternDetailView pattern={data.pattern} bind:designQuery={place.designQuery} />
	{/if}
{/key}
