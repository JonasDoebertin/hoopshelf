<script lang="ts">
	import { onMount } from 'svelte';

	let version = $state<string>();

	onMount(async () => {
		try {
			const response = await fetch('/api/health');
			if (response.ok) {
				const health = (await response.json()) as { version: string };
				version = health.version;
			}
		} catch {
			version = undefined;
		}
	});
</script>

<h1>Hoopshelf</h1>
{#if version}
	<p>Version {version}</p>
{/if}
