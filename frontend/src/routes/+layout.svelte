<script lang="ts">
	import '../app.css';
	import favicon from '#lib/assets/favicon.svg';
	import PhoneHeader from '#lib/components/PhoneHeader.svelte';
	import PhoneTabBar from '#lib/components/PhoneTabBar.svelte';
	import TopBar from '#lib/components/TopBar.svelte';
	import ToastRegion from '#lib/features/ToastRegion.svelte';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="app">
	<TopBar toReviewCount={data.summary?.to_review_count ?? 0} />
	<PhoneHeader />
	<main>
		{@render children()}
	</main>
	<PhoneTabBar />
</div>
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
