<script lang="ts">
	import { resolve } from '$app/paths';
	import { markPageBehind } from '#lib/features/detail/page-behind.svelte.js';
	import PatternReview from '#lib/features/editor/PatternReview.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	markPageBehind(
		'patternBehind',
		(url) => url.pathname === resolve('/patterns/[id]', { id: String(data.pattern.id) })
	);
</script>

{#key data.pattern.id}
	<PatternReview
		pattern={data.pattern}
		categories={data.categories}
		aiEnabled={data.aiEnabled}
		mode="edit"
	/>
{/key}
