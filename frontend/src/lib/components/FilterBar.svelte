<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import LayoutGrid from '@lucide/svelte/icons/layout-grid';
	import List from '@lucide/svelte/icons/list';
	import { MediaQuery } from 'svelte/reactivity';
	import { t } from '#lib/i18n/index.svelte.js';
	import ActionMenu from './ActionMenu.svelte';
	import BottomSheet from './BottomSheet.svelte';
	import Field from './Field.svelte';
	import type {
		FilterChoice,
		FilterMenu,
		FilterMenuSearch,
		FilterOption,
		SelectMode,
		ViewMode
	} from './filter-bar.js';
	import FilterChip from './FilterChip.svelte';

	type Props = {
		statuses: (FilterChoice & { phoneLabel?: string })[];
		menus: FilterMenu[];
		sort: FilterMenu;
		select: SelectMode;
		view: ViewMode;
		onview: (view: ViewMode) => void;
	};

	let { statuses, menus, sort, select, view, onview }: Props = $props();

	const phone = new MediaQuery('max-width: 639px');
	let openSheetTitle = $state<string | null>(null);

	const openSheet = $derived(
		[...menus, sort].find((menu) => menu.title === openSheetTitle) ?? null
	);

	const views = $derived([
		{ mode: 'grid' as const, icon: LayoutGrid, label: t('filter.viewGrid') },
		{ mode: 'list' as const, icon: List, label: t('filter.viewList') }
	]);

	function closeSheet() {
		openSheet?.onclose?.();
		openSheetTitle = null;
	}

	/** A sheet that picks any number of values stays open, so she can pick several. */
	function pick(menu: FilterMenu, option: FilterOption) {
		if (menu.selection !== 'multiple') closeSheet();
		option.onselect();
	}
</script>

{#snippet searchField(search: FilterMenuSearch)}
	<Field
		kind="search"
		label={search.label}
		placeholder={search.placeholder}
		value={search.value}
		autocomplete="off"
		oninput={(event: Event & { currentTarget: HTMLInputElement }) =>
			search.oninput(event.currentTarget.value)}
		onclear={() => search.oninput('')}
	/>
{/snippet}

{#snippet menuChip(menu: FilterMenu)}
	{#if phone.current}
		<FilterChip
			active={menu.active}
			aria-haspopup="dialog"
			onclick={() => (openSheetTitle = menu.title)}
		>
			{menu.phoneLabel ?? menu.label}
		</FilterChip>
	{:else}
		<ActionMenu
			label={menu.title}
			align={menu.align ?? 'start'}
			selection={menu.selection}
			items={menu.options}
			onclose={menu.onclose}
		>
			{#snippet header()}
				{#if menu.search}
					{@render searchField(menu.search)}
				{/if}
			{/snippet}
			{#snippet footer()}
				{#if menu.note}
					<p class="note">{menu.note}</p>
				{/if}
			{/snippet}
			{#snippet trigger({ props })}
				<FilterChip {...props} active={menu.active} icon={ChevronDown}>{menu.label}</FilterChip>
			{/snippet}
		</ActionMenu>
	{/if}
{/snippet}

{#snippet selectButton()}
	<button
		type="button"
		class="select touch-target"
		class:active={select.active}
		aria-pressed={select.active}
		data-select-toggle
		onclick={select.ontoggle}
	>
		{#if select.active}<Check size={16} aria-hidden="true" />{/if}
		{t('filter.select')}
	</button>
{/snippet}

<div class="filter-bar" role="group" aria-label={t('filter.label')}>
	<div class="chips">
		{#each statuses as status (status.label)}
			<FilterChip active={status.active} onclick={status.onselect}>
				{phone.current ? (status.phoneLabel ?? status.label) : status.label}
			</FilterChip>
		{/each}
		{#each menus as menu (menu.title)}
			{@render menuChip(menu)}
		{/each}
		<span class="spacer"></span>
		{#if !phone.current}{@render selectButton()}{/if}
		{@render menuChip({ ...sort, align: 'end' })}
		<div class="view-switch" role="group" aria-label={t('filter.view')}>
			{#each views as option (option.mode)}
				<button
					type="button"
					class="view touch-target"
					class:current={view === option.mode}
					aria-label={option.label}
					title={option.label}
					aria-pressed={view === option.mode}
					onclick={() => onview(option.mode)}
				>
					<option.icon size={18} aria-hidden="true" />
				</button>
			{/each}
		</div>
	</div>
	{#if phone.current}{@render selectButton()}{/if}
</div>

{#if openSheet}
	{@const menu = openSheet}
	<BottomSheet
		open
		title={menu.title}
		cancelLabel={menu.selection === 'multiple' ? t('filter.done') : undefined}
		oncancel={closeSheet}
	>
		{#if menu.search}
			<div class="sheet-search">{@render searchField(menu.search)}</div>
		{/if}
		<ul class="sheet-options">
			{#each menu.options as option (option.key)}
				<li>
					<button
						type="button"
						class="sheet-option"
						aria-pressed={option.checked}
						onclick={() => pick(menu, option)}
					>
						<span class="sheet-label">{option.label}</span>
						{#if option.checked}
							<Check class="check" size={20} aria-hidden="true" />
						{/if}
					</button>
				</li>
			{/each}
		</ul>
		<div class="sheet-note" role="status">
			{#if menu.note}
				<p class="note">{menu.note}</p>
			{/if}
		</div>
	</BottomSheet>
{/if}

<style>
	.filter-bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px;
	}

	.chips {
		display: contents;
	}

	.spacer {
		flex: 1;
	}

	.select {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		gap: 8px;
		height: 40px;
		padding: 0 14px;
		border: 1px solid var(--border-strong);
		border-radius: 10px;
		background: var(--surface);
		color: var(--text);
		font: 600 14px/1 var(--font-body);
		white-space: nowrap;
		cursor: pointer;
	}

	.select:hover:not(.active) {
		background: var(--surface-sunken);
	}

	.select.active {
		border-color: var(--accent);
		background: var(--accent-soft);
		color: var(--accent-ink);
	}

	.select:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.view-switch {
		display: flex;
		flex-shrink: 0;
		gap: 2px;
		padding: 3px;
		border-radius: 10px;
		background: var(--surface-sunken);
	}

	.view {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 40px;
		height: 34px;
		padding: 0;
		border: 0;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--text-muted);
		cursor: pointer;
	}

	.view.current {
		background: var(--surface);
		color: var(--text);
	}

	.view:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 1px;
	}

	@media (max-width: 1199px) {
		.view {
			width: 44px;
		}
	}

	.note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.sheet-note {
		display: contents;
	}

	.sheet-search {
		margin-bottom: 8px;
	}

	.sheet-options {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.sheet-option {
		display: flex;
		align-items: center;
		gap: 12px;
		width: 100%;
		min-height: 52px;
		padding: 0 4px;
		border: 0;
		border-bottom: 1px solid var(--border);
		background: transparent;
		color: var(--text);
		font: 400 16px/1.3 var(--font-body);
		text-align: left;
		cursor: pointer;
	}

	.sheet-label {
		flex: 1;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.sheet-option :global(.check) {
		flex-shrink: 0;
		color: var(--accent);
	}

	@media (min-width: 640px) and (max-width: 1199px) {
		.filter-bar {
			gap: 8px;
		}

		.spacer {
			margin-left: -8px;
		}

		.select {
			order: 1;
			margin-left: auto;
		}

		/* The full row has no space for it, and a wider button would jump to a row of its own. */
		.select :global(svg) {
			display: none;
		}
	}

	@media (max-width: 639px) {
		.filter-bar {
			flex-wrap: nowrap;
			gap: 8px;
			margin-left: -16px;
		}

		/* The chips fade out before Select. The space after the last one keeps it out of the fade. */
		.chips {
			--fade: 32px;
			display: flex;
			flex: 1;
			gap: 8px;
			min-width: 0;
			margin-block: -4px;
			padding: 4px var(--fade) 4px 16px;
			overflow-x: auto;
			scroll-padding-inline: 16px var(--fade);
			scrollbar-width: none;
			mask-image: linear-gradient(to left, transparent, black var(--fade));
		}

		.select {
			gap: var(--check-gap);
			height: 44px;
			border-radius: var(--radius-pill);
			--check-gap: 6px;
			--check-size: 16px;
		}

		/* As wide as with the check mark, so the row does not jump. */
		.select:not(.active) {
			padding-inline: calc(14px + (var(--check-size) + var(--check-gap)) / 2);
		}

		.spacer {
			display: none;
		}
	}
</style>
