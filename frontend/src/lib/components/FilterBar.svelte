<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import LayoutGrid from '@lucide/svelte/icons/layout-grid';
	import List from '@lucide/svelte/icons/list';
	import { MediaQuery } from 'svelte/reactivity';
	import { t } from '#lib/i18n/index.svelte.js';
	import ActionMenu from './ActionMenu.svelte';
	import BottomSheet from './BottomSheet.svelte';
	import type { FilterChoice, FilterMenu, FilterOption, ViewMode } from './filter-bar.js';
	import FilterChip from './FilterChip.svelte';

	type Props = {
		statuses: (FilterChoice & { phoneLabel?: string })[];
		menus: FilterMenu[];
		sort: FilterMenu;
		view: ViewMode;
		onview: (view: ViewMode) => void;
	};

	let { statuses, menus, sort, view, onview }: Props = $props();

	const phone = new MediaQuery('max-width: 639px');
	let openSheet = $state<FilterMenu | null>(null);

	const views = $derived([
		{ mode: 'grid' as const, icon: LayoutGrid, label: t('filter.viewGrid') },
		{ mode: 'list' as const, icon: List, label: t('filter.viewList') }
	]);

	function pick(option: FilterOption) {
		openSheet = null;
		option.onselect();
	}
</script>

{#snippet menuChip(menu: FilterMenu)}
	{#if phone.current}
		<FilterChip active={menu.active} aria-haspopup="dialog" onclick={() => (openSheet = menu)}>
			{menu.phoneLabel ?? menu.label}
		</FilterChip>
	{:else}
		<ActionMenu
			label={menu.title}
			align={menu.align ?? 'start'}
			selection={menu.selection}
			items={menu.options}
		>
			{#snippet trigger({ props })}
				<FilterChip {...props} active={menu.active} icon={ChevronDown}>{menu.label}</FilterChip>
			{/snippet}
		</ActionMenu>
	{/if}
{/snippet}

<div class="filter-bar" role="group" aria-label={t('filter.label')}>
	{#each statuses as status (status.label)}
		<FilterChip active={status.active} onclick={status.onselect}>
			{phone.current ? (status.phoneLabel ?? status.label) : status.label}
		</FilterChip>
	{/each}
	{#each menus as menu (menu.title)}
		{@render menuChip(menu)}
	{/each}
	<span class="spacer"></span>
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

{#if openSheet}
	<BottomSheet open title={openSheet.title} oncancel={() => (openSheet = null)}>
		<ul class="sheet-options">
			{#each openSheet.options as option (option.label)}
				<li>
					<button
						type="button"
						class="sheet-option"
						aria-pressed={option.checked}
						onclick={() => pick(option)}
					>
						<span class="sheet-label">{option.label}</span>
						{#if option.checked}
							<Check class="check" size={20} aria-hidden="true" />
						{/if}
					</button>
				</li>
			{/each}
		</ul>
	</BottomSheet>
{/if}

<style>
	.filter-bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px;
	}

	.spacer {
		flex: 1;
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

	@media (max-width: 639px) {
		.filter-bar {
			flex-wrap: nowrap;
			gap: 8px;
			margin: 0 -16px;
			padding: 0 16px;
			overflow-x: auto;
			scrollbar-width: none;
		}

		.spacer {
			display: none;
		}
	}
</style>
