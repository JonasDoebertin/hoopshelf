<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import favicon from '#lib/assets/favicon.svg';
	import PhoneHeader from '#lib/components/PhoneHeader.svelte';
	import PhoneTabBar from '#lib/components/PhoneTabBar.svelte';
	import TopBar from '#lib/components/TopBar.svelte';
	import ToastRegion from '#lib/features/ToastRegion.svelte';
	import UploadCorner from '#lib/features/upload/UploadCorner.svelte';
	import WindowDropTarget from '#lib/features/upload/WindowDropTarget.svelte';
	import { upload } from '#lib/stores/upload.svelte.js';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	const tabletOrLaptop = new MediaQuery('min-width: 640px');
	const startUpload = (files: File[]) => void upload.start(files);

	onMount(() => {
		void upload.resume();
	});
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="app">
	<TopBar toReviewCount={data.summary?.to_review_count ?? 0} onupload={startUpload} />
	<PhoneHeader />
	<main>
		{@render children()}
	</main>
	<PhoneTabBar />
</div>
{#if tabletOrLaptop.current}
	<UploadCorner />
	<WindowDropTarget onfiles={startUpload} />
{/if}
<ToastRegion />

<style>
	.app {
		display: flex;
		flex-direction: column;
		min-height: 100dvh;
	}

	main {
		display: flex;
		flex: 1;
		flex-direction: column;
	}

	@media (max-width: 639px) {
		main {
			padding-bottom: calc(84px + env(safe-area-inset-bottom));
		}
	}
</style>
