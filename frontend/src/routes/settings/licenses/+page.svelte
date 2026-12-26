<script lang="ts">
	import LicensesView from '#lib/features/settings/LicensesView.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<LicensesView
	settings={data.settings}
	categoryList={data.categoryList}
	about={data.about}
	content={{ kind: 'list', groups: data.licenses.groups }}
/>
