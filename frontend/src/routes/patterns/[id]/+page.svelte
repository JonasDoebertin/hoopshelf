<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
	import PatternDetailView from '#lib/features/detail/PatternDetailView.svelte';
	import PhoneDetailView from '#lib/features/detail/PhoneDetailView.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const phone = new MediaQuery('max-width: 639px');
</script>

{#key data.pattern.id}
	{#if phone.current}
		<PhoneDetailView pattern={data.pattern} />
	{:else}
		<PatternDetailView pattern={data.pattern} />
	{/if}
{/key}
