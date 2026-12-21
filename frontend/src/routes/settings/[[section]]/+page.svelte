<script lang="ts">
	import SettingsPage from '#lib/features/settings/SettingsPage.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<SettingsPage settings={data.settings} categories={data.categories} section={data.section} />
