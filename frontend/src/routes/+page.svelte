<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '#lib/api/client.js';

	let version = $state<string>();

	onMount(async () => {
		try {
			const { data } = await api.GET('/api/health');
			version = data?.version;
		} catch {
			version = undefined;
		}
	});
</script>

<h1>Hoopshelf</h1>
{#if version}
	<p>Version {version}</p>
{/if}
