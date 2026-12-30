<script lang="ts">
	import '../app.css';
	import { untrack } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { navigating, page } from '$app/state';
	import favicon from '#lib/assets/favicon.svg';
	import PhoneHeader from '#lib/components/PhoneHeader.svelte';
	import PhoneTabBar from '#lib/components/PhoneTabBar.svelte';
	import TopBar from '#lib/components/TopBar.svelte';
	import PatternPageSkeleton from '#lib/features/detail/PatternPageSkeleton.svelte';
	import LibrarySearchField from '#lib/features/library/LibrarySearchField.svelte';
	import { librarySearch } from '#lib/features/library/search.svelte.js';
	import ToastRegion from '#lib/features/ToastRegion.svelte';
	import {
		announceFinishedUploads,
		closeOnItsPattern
	} from '#lib/features/upload/ready-toast.svelte.js';
	import { itemsWithProblems } from '#lib/features/upload/queue.js';
	import UploadCorner from '#lib/features/upload/UploadCorner.svelte';
	import WindowDropTarget from '#lib/features/upload/WindowDropTarget.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { showsPattern } from '#lib/navigation.js';
	import { patternSelection } from '#lib/stores/pattern-selection.svelte.js';
	import { upload } from '#lib/stores/upload.svelte.js';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	const tabletOrLaptop = new MediaQuery('min-width: 640px');
	const startUpload = (files: File[]) => void upload.start(files);
	const warnBeforeLosingUploads = (event: BeforeUnloadEvent) => {
		if (upload.sending) event.preventDefault();
	};
	const onPatternPage = $derived(!page.error && (page.route.id?.startsWith('/patterns/') ?? false));
	const onSettingsSection = $derived(
		!page.error &&
			((page.route.id === '/settings/[[section=settingsSection]]' &&
				Boolean(page.params.section)) ||
				page.route.id === '/settings/licenses' ||
				page.route.id === '/settings/licenses/[id=integer]')
	);
	const onSignInPage = $derived(page.route.id === '/sign-in');
	const withPhoneHeader = $derived(!onPatternPage && !onSettingsSection);
	/** While patterns are picked, the selection bar takes the place of the tab bar. */
	const withTabBar = $derived(!onPatternPage && !patternSelection.active);
	const onReviewList = $derived(page.route.id === '/to-review');
	const nothingToSearch = $derived(
		data.summary?.pattern_count === 0 && !(onReviewList && data.summary.to_review_count > 0)
	);

	/** A pattern page waits for its data; a skeleton shows once the wait becomes noticeable. */
	const SKELETON_DELAY_MS = 150;
	const openingPatternPage = $derived(
		navigating.to?.route.id === '/patterns/[id]' &&
			navigating.to?.url.pathname !== page.url.pathname
	);
	let showPatternSkeleton = $state(false);

	$effect(() => {
		if (!openingPatternPage) {
			showPatternSkeleton = false;
			return;
		}
		const timer = setTimeout(() => (showPatternSkeleton = true), SKELETON_DELAY_MS);
		return () => clearTimeout(timer);
	});

	announceFinishedUploads(
		upload,
		(patternId) =>
			tabletOrLaptop.current ||
			page.url.pathname === resolve('/upload') ||
			(patternId !== null && showsPattern(page.url.pathname, patternId)),
		(patternId) => {
			if (patternId === null) {
				if (itemsWithProblems(upload.items).length === 0) upload.dismiss();
				void goto(resolve('/to-review'));
				return;
			}
			upload.dismiss();
			void goto(resolve('/patterns/[id]/review', { id: String(patternId) }));
		}
	);

	closeOnItsPattern(upload, () => page.url.pathname);

	$effect(() => {
		if (!onSignInPage) untrack(() => void upload.resume());
	});
</script>

<svelte:window onbeforeunload={warnBeforeLosingUploads} />

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

{#if onSignInPage}
	{@render children()}
{:else}
	<div class="app" class:with-tab-bar={withTabBar}>
		<TopBar toReviewCount={data.summary?.to_review_count ?? 0} onupload={startUpload}>
			{#snippet search()}
				<LibrarySearchField placeholder={t('search.placeholder')} />
			{/snippet}
		</TopBar>
		{#if withPhoneHeader}
			<PhoneHeader
				onsearch={nothingToSearch ? undefined : () => void librarySearch.requestFocus()}
			/>
		{/if}
		<main>
			{@render children()}
		</main>
		{#if withTabBar}
			<PhoneTabBar />
		{/if}
	</div>
	{#if showPatternSkeleton}
		<PatternPageSkeleton withHeader={withPhoneHeader} {withTabBar} />
	{/if}
	{#if tabletOrLaptop.current}
		<UploadCorner />
		<WindowDropTarget onfiles={startUpload} />
	{/if}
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
		.with-tab-bar main {
			padding-bottom: calc(84px + env(safe-area-inset-bottom));
		}
	}
</style>
