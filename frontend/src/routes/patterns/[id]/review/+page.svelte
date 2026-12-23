<script lang="ts">
	import PatternReview from '#lib/features/editor/PatternReview.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

{#key data.pattern.id}
	<PatternReview pattern={data.pattern} categories={data.categories} aiEnabled={data.aiEnabled} />
{/key}
