<script lang="ts">
	import { type Snippet, tick, untrack } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import { goto, invalidate, onNavigate, snapshot } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { LIBRARY_SUMMARY_DEPENDENCY, PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
	import { listPatterns, type PatternPage, type PatternSummary } from '#lib/api/patterns.js';
	import { refreshPatternList } from '#lib/api/refresh-library.js';
	import type { components } from '#lib/api/schema.js';
	import Banner from '#lib/components/Banner.svelte';
	import Button from '#lib/components/Button.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import FilterBar from '#lib/components/FilterBar.svelte';
	import type { FilterMenu, ViewMode } from '#lib/components/filter-bar.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { patternSelection } from '#lib/stores/pattern-selection.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import { upload } from '#lib/stores/upload.svelte.js';
	import LibrarySearchField from './LibrarySearchField.svelte';
	import {
		chooseView,
		effectiveView,
		hasFilters,
		isSearching,
		LIBRARY_SORTS,
		type LibraryQuery,
		type LibrarySort,
		parseLibraryQuery,
		type PatternListParams
	} from './libraryQuery.js';
	import { librarySort } from './librarySort.svelte.js';
	import MergeDialog from './MergeDialog.svelte';
	import PatternGrid from './PatternGrid.svelte';
	import PatternList from './PatternList.svelte';
	import { PatternPages } from './patternPages.svelte.js';
	import SelectionBar from './SelectionBar.svelte';
	import { libraryPathOf } from './search.svelte.js';
	import { showLibrary } from './showLibrary.js';
	import { LibraryTaxonomy } from './taxonomy.svelte.js';

	type Props = {
		firstPage: Promise<PatternPage | null>;
		/** The list parameters `firstPage` was asked with; later pages use them too. */
		listParams: PatternListParams;
		/** Aborts the request of `firstPage` once a newer query replaces it. */
		cancelFirstPage?: () => void;
		summary: components['schemas']['LibrarySummary'] | null;
		/** Set on the review list, which always shows one status. */
		fixedStatus?: 'to_review';
		/** Shown instead of the list while the library holds no pattern at all. */
		firstRun?: Snippet;
	};

	let { firstPage, listParams, cancelFirstPage, summary, fixedStatus, firstRun }: Props = $props();

	const NEXT_PAGE_MARGIN = '800px 0px';

	const phone = new MediaQuery('max-width: 639px');
	const pages = new PatternPages();
	const taxonomy = new LibraryTaxonomy();
	let sentinelVisible = $state(false);
	let shownListParams = '';
	let filterBar = $state<HTMLElement>();
	let merging = $state(false);

	const query = $derived(parseLibraryQuery(page.url));
	const status = $derived(fixedStatus ?? query.status);
	const view = $derived(effectiveView(query));
	const searching = $derived(isSearching(query));
	const ownPath = $derived(fixedStatus ? resolve('/to-review') : resolve('/'));
	/** Only what she chose counts, not the status the review list always shows. */
	const filtered = $derived(
		searching || hasFilters(fixedStatus ? { ...query, status: null } : query)
	);

	/** Where she was in the list, kept with the history entry so going back returns there. */
	type Place = { listParams: string; count: number; scrollY: number };

	function startPages(keep: number): Promise<boolean> {
		const params = listParams;
		return pages.start(
			firstPage,
			(offset, limit, signal) => listPatterns(fetch, { ...params, offset, limit }, { signal }),
			{ keep, cancelFirstPage }
		);
	}

	/** Coming back to the same list, as from the other view, needs no patterns asked for again. */
	async function returnTo({ listParams: placeParams, count, scrollY }: Place): Promise<void> {
		if (placeParams !== shownListParams) return;
		const shown = (pages.items?.length ?? 0) >= count;
		if (!shown && !(await startPages(count))) return;
		await tick();
		window.scrollTo({ top: scrollY });
	}

	$effect(() => {
		const paramsKey = JSON.stringify(listParams);
		const refreshed = paramsKey === shownListParams;
		shownListParams = paramsKey;
		const keep = refreshed ? untrack(() => pages.items?.length ?? 0) : 0;
		if (refreshed) taxonomy.reload();
		void startPages(keep);
	});

	snapshot<Place>({
		id: 'library-place',
		capture: () => ({
			listParams: shownListParams,
			count: pages.items?.length ?? 0,
			scrollY: window.scrollY
		}),
		restore: (place) => void returnTo(place)
	});

	$effect(() => () => pages.stop());

	$effect(() => {
		void summary;
		taxonomy.reload();
	});

	$effect(() => {
		if (sentinelVisible && pages.hasMore && !pages.loadingMore && !pages.loading) {
			void pages.loadMore();
		}
	});

	function show(next: LibraryQuery, path: string = ownPath) {
		void showLibrary(path, next);
	}

	function sortBy(sort: LibrarySort) {
		if (sort === librarySort.current) return;
		librarySort.choose(sort);
		void refreshPatternList();
	}

	function watchNextPage(sentinel: HTMLElement) {
		const observer = new IntersectionObserver(
			([entry]) => (sentinelVisible = entry.isIntersecting),
			{ rootMargin: NEXT_PAGE_MARGIN }
		);
		observer.observe(sentinel);
		return () => {
			observer.disconnect();
			sentinelVisible = false;
		};
	}

	/** What was picked belongs to the library; another page ends picking. */
	onNavigate(({ to }) => {
		if (!to || libraryPathOf(to.url.pathname) === null) patternSelection.stop();
	});

	const hiddenPickCount = $derived.by(() => {
		if (pages.items === null) return 0;
		const shown = new Set(pages.items.map(({ id }) => id));
		return patternSelection.patterns.filter(({ id }) => !shown.has(id)).length;
	});

	const selection = $derived(patternSelection.active ? patternSelection : undefined);

	function toggleSelecting() {
		if (patternSelection.active) patternSelection.stop();
		else patternSelection.start();
	}

	/** The bar goes away with its buttons, so focus returns to where picking began. */
	function cancelSelecting() {
		patternSelection.stop();
		filterBar?.querySelector<HTMLElement>('[data-select-toggle]')?.focus();
	}

	async function showSet(set: PatternSummary) {
		const merged = patternSelection.patterns;
		merging = false;
		for (const pattern of merged) upload.forgetPattern(pattern.id);
		toasts.show(t('merge.done', { count: merged.length }));
		await goto(resolve('/patterns/[id]/edit', { id: String(set.id) }), {
			invalidate: [LIBRARY_SUMMARY_DEPENDENCY, PATTERN_LIST_DEPENDENCY]
		});
	}

	function toggleTag(tag: string) {
		const tags = query.tags.includes(tag)
			? query.tags.filter((chosen) => chosen !== tag)
			: [...query.tags, tag];
		show({ ...query, tags });
	}

	const title = $derived.by(() => {
		if (searching) return t('library.results', { query: query.q });
		return fixedStatus ? t('nav.toReview') : t('library.title');
	});

	const subline = $derived.by(() => {
		if (!filtered && !fixedStatus && summary) {
			return t('library.summary', {
				patterns: t('library.patterns', { count: summary.pattern_count }),
				designs: t('pattern.designs', { count: summary.design_count })
			});
		}
		return pages.items === null ? '' : t('library.patterns', { count: pages.total });
	});

	const statuses = $derived([
		{
			label: t('filter.allPatterns'),
			phoneLabel: t('filter.all'),
			active: status === null,
			onselect: () => show({ ...query, status: null }, resolve('/'))
		},
		{
			label: t('filter.toReview', { count: summary?.to_review_count ?? 0 }),
			active: status === 'to_review',
			onselect: () => {
				if (!fixedStatus) show({ ...query, status: 'to_review' });
			}
		}
	]);

	const chosenCategory = $derived(taxonomy.categories.find(({ id }) => id === query.category));
	const tagNames = $derived([
		...taxonomy.tags,
		...query.tags.filter((tag) => !taxonomy.tags.includes(tag))
	]);
	const tagNote = $derived.by(() => {
		if (taxonomy.tagsFailed) return t('filter.loadFailed');
		if (taxonomy.tagFilter.trim() && taxonomy.tags.length === 0) return t('filter.noTagMatch');
		return undefined;
	});

	const menus = $derived<FilterMenu[]>([
		{
			label: chosenCategory?.name ?? t('filter.category'),
			title: t('filter.category'),
			active: query.category !== null,
			selection: 'single',
			note: taxonomy.categoriesFailed ? t('filter.loadFailed') : undefined,
			options: [
				{
					key: 'all',
					label: t('filter.all'),
					checked: query.category === null,
					onselect: () => show({ ...query, category: null })
				},
				...taxonomy.categories.map((category) => ({
					key: `category:${category.id}`,
					label: category.name,
					checked: category.id === query.category,
					onselect: () => show({ ...query, category: category.id })
				}))
			]
		},
		{
			label: query.tags.length > 0 ? query.tags.join(', ') : t('filter.tags'),
			title: t('filter.tags'),
			active: query.tags.length > 0,
			selection: 'multiple',
			search: {
				label: t('filter.findTag'),
				placeholder: t('filter.findTagPlaceholder'),
				value: taxonomy.tagFilter,
				oninput: (text: string) => taxonomy.filterTags(text)
			},
			note: tagNote,
			onclose: () => taxonomy.filterTags(''),
			options: [
				{
					key: 'all',
					label: t('filter.all'),
					checked: query.tags.length === 0,
					onselect: () => show({ ...query, tags: [] })
				},
				...tagNames.map((tag) => ({
					key: `tag:${tag}`,
					label: tag,
					checked: query.tags.includes(tag),
					onselect: () => toggleTag(tag)
				}))
			]
		}
	]);

	const sortMenu = $derived<FilterMenu>({
		label: t(`sort.${librarySort.current}`),
		phoneLabel: t('filter.sort'),
		title: t('filter.sort'),
		active: false,
		selection: 'single',
		options: LIBRARY_SORTS.map((sort) => ({
			key: sort,
			label: t(`sort.${sort}`),
			checked: sort === librarySort.current,
			onselect: () => sortBy(sort)
		}))
	});

	/** Without the summary, the list itself tells whether the library holds any pattern. */
	const libraryIsEmpty = $derived(
		Boolean(firstRun) &&
			(summary ? summary.pattern_count === 0 : pages.items !== null && !pages.loading) &&
			!pages.items?.length &&
			!filtered
	);
	const nothingFound = $derived(pages.items?.length === 0 && !pages.loading);
	/** Read out once the results of a search or filter are in, as the list itself stays silent. */
	const resultCount = $derived(
		filtered && pages.items !== null && !pages.loading
			? t('library.patterns', { count: pages.total })
			: ''
	);
</script>

{#if libraryIsEmpty && firstRun}
	<h1 class="visually-hidden">{title}</h1>
	{@render firstRun()}
{:else}
	<div class="library-view">
		<header class="page-head" class:searching>
			<h1 class="page-title">{title}</h1>
			{#if subline}
				<p class="page-sub">{subline}</p>
			{/if}
			<p class="visually-hidden" role="status">{resultCount}</p>
		</header>
		<div class="page-search">
			<LibrarySearchField
				placeholder={phone.current ? t('search.phonePlaceholder') : t('search.placeholder')}
				takesFocusRequests
			/>
		</div>
		<div bind:this={filterBar}>
			<FilterBar
				{statuses}
				{menus}
				sort={sortMenu}
				select={{ active: patternSelection.active, ontoggle: toggleSelecting }}
				{view}
				onview={(mode: ViewMode) => show(chooseView(query, mode))}
			/>
		</div>
		<div class="results">
			{#if pages.failed}
				<Banner
					tone="danger"
					actionLabel={t('loadFailed.retry')}
					onaction={() => void invalidate(PATTERN_LIST_DEPENDENCY)}
				>
					{t('loadFailed.text')}
				</Banner>
			{:else if nothingFound}
				<div class="nothing-found">
					{#if fixedStatus && !filtered}
						<EmptyState title={t('toReview.empty.title')} text={t('toReview.empty.text')} />
					{:else}
						<EmptyState title={t('library.noResults.title')} text={t('library.noResults.text')}>
							<Button type="secondary" href={resolve('/')}>{t('library.noResults.action')}</Button>
						</EmptyState>
					{/if}
				</div>
			{:else if view === 'grid'}
				<PatternGrid
					patterns={pages.items}
					busy={pages.loading}
					loadingMore={pages.loadingMore}
					{selection}
				/>
			{:else}
				<PatternList
					patterns={pages.items}
					busy={pages.loading}
					loadingMore={pages.loadingMore}
					{selection}
				/>
			{/if}
			{#if pages.moreFailed}
				<Banner
					tone="danger"
					actionLabel={t('loadFailed.retry')}
					onaction={() => void pages.retryMore()}
				>
					{t('loadFailed.text')}
				</Banner>
			{/if}
			{#if pages.hasMore}
				<div class="next-page" aria-hidden="true" {@attach watchNextPage}></div>
			{/if}
		</div>
		{#if patternSelection.active}
			<div class="bar-space" aria-hidden="true"></div>
			<SelectionBar
				count={patternSelection.patterns.length}
				hiddenCount={hiddenPickCount}
				canMerge={patternSelection.canMerge}
				oncancel={cancelSelecting}
				onmerge={() => (merging = true)}
			/>
		{/if}
	</div>
{/if}

{#if merging}
	<MergeDialog
		patterns={patternSelection.patterns}
		onclose={() => (merging = false)}
		onmerged={(set: PatternSummary) => void showSet(set)}
	/>
{/if}

<style>
	.library-view {
		display: flex;
		flex-direction: column;
		gap: 14px;
		padding: 16px;
	}

	.page-head {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		column-gap: 16px;
	}

	.page-title {
		margin: 0;
		color: var(--text);
		font: 700 24px/1.25 var(--font-heading);
	}

	.page-sub {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.4 var(--font-body);
	}

	.page-search {
		order: -1;
	}

	.page-search :global(.box.search) {
		border-color: var(--border-input);
		background: var(--surface);
	}

	.results {
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.nothing-found {
		display: flex;
		justify-content: center;
		padding: 24px 0;
	}

	.bar-space {
		height: var(--bottom-bar-height, 0);
	}

	.next-page {
		height: 1px;
	}

	@media (max-width: 639px) {
		.page-head:not(.searching) {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip-path: inset(50%);
			white-space: nowrap;
		}
	}

	@media (min-width: 640px) {
		.library-view {
			gap: 20px;
			padding: 28px 32px;
		}

		.page-search {
			order: 0;
		}

		.page-search :global(.box.search) {
			height: 48px;
		}

		.page-title {
			font-size: 32px;
			line-height: 1.3;
		}
	}

	@media (min-width: 1200px) {
		.library-view {
			gap: 24px;
			padding: 36px 64px;
		}

		.page-search {
			display: none;
		}

		.page-title {
			font-size: 36px;
		}
	}
</style>
