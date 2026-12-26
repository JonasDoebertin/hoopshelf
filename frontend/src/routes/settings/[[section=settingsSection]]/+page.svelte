<script lang="ts">
	import SettingsPage from '#lib/features/settings/SettingsPage.svelte';
	import type { PageProps } from './$types';

	let { data, params }: PageProps = $props();
</script>

<SettingsPage
	settings={data.settings}
	categoryList={data.categoryList}
	about={data.about}
	section={params.section ?? null}
/>
