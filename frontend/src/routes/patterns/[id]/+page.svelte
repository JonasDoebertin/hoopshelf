<script lang="ts">
	import PatternDetailView from '#lib/features/detail/PatternDetailView.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

{#key data.pattern.id}
	<PatternDetailView pattern={data.pattern} />
{/key}
