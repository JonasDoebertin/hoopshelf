<script lang="ts">
	import LibraryView from '#lib/features/library/LibraryView.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<LibraryView
	firstPage={data.firstPage}
	listParams={data.listParams}
	cancelFirstPage={data.cancelFirstPage}
	summary={data.summary}
	fixedStatus="to_review"
/>
