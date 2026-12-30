<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import FileText from '@lucide/svelte/icons/file-text';
	import Spline from '@lucide/svelte/icons/spline';
	import type { components } from '#lib/api/schema.js';
	import ActionMenu from '#lib/components/ActionMenu.svelte';
	import type { ActionMenuItem } from '#lib/components/action-menu.js';
	import { announceCompanionArchive } from '#lib/components/companion-files.js';
	import DesignItem from '#lib/components/DesignItem.svelte';
	import Field from '#lib/components/Field.svelte';
	import IconButton from '#lib/components/IconButton.svelte';
	import { THUMB_MAX_PX } from '#lib/components/image-size.js';
	import { formatDimensions } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import {
		type DesignsView,
		filterDesigns,
		isLargeSet,
		storeDesignsView,
		storedDesignsView
	} from './designs-view.js';

	type DesignOut = components['schemas']['DesignOut'];

	type Props = {
		designs: DesignOut[];
		/** What she typed to filter the designs of a large set. */
		query?: string;
	};

	let { designs, query = $bindable('') }: Props = $props();

	const headingId = $props.id();
	const largeSet = $derived(isLargeSet(designs.length));
	let chosenView = $state<DesignsView | null>(storedDesignsView());

	const view = $derived<DesignsView>(largeSet ? (chosenView ?? 'tiles') : 'details');
	const shown = $derived(largeSet ? filterDesigns(designs, query) : designs);
	const views: { value: DesignsView; label: () => string }[] = [
		{ value: 'tiles', label: () => t('detail.designs.tiles') },
		{ value: 'details', label: () => t('detail.designs.details') }
	];

	function choose(value: DesignsView) {
		chosenView = value;
		storeDesignsView(value);
	}

	function size(design: DesignOut): string | null {
		return design.width_mm !== null && design.height_mm !== null
			? formatDimensions(design.width_mm, design.height_mm)
			: null;
	}

	function fileItems(design: DesignOut): ActionMenuItem[] {
		const files = design.files.map((file) => ({
			label: file.name,
			href: file.download_url,
			onselect: () => announceCompanionArchive(file)
		}));
		const instructions = design.instructions.map((instruction, index) => ({
			label: instruction.name,
			icon: FileText,
			iconTone: 'danger' as const,
			href: instruction.view_url ?? instruction.download_url,
			newTab: instruction.view_url !== null,
			separated: index === 0 && files.length > 0
		}));
		return [...files, ...instructions];
	}
</script>

<section class="designs-panel" aria-labelledby="{headingId}-title">
	<div class="head">
		<h2 class="title" id="{headingId}-title">{t('editor.designs.title')}</h2>
		{#if largeSet}
			<span class="count">{t('pattern.designs', { count: designs.length })}</span>
		{/if}
	</div>

	{#if largeSet}
		<div class="tools">
			<span class="filter">
				<Field
					kind="search"
					label={t('designs.filter')}
					placeholder={t('detail.designs.filterPlaceholder')}
					bind:value={query}
				/>
			</span>
			<div class="view-switch" role="group" aria-label={t('filter.view')}>
				{#each views as { value, label } (value)}
					<button
						type="button"
						class="segment touch-target"
						class:active={view === value}
						aria-pressed={view === value}
						onclick={() => choose(value)}
					>
						{label()}
					</button>
				{/each}
			</div>
		</div>
	{/if}

	{#if shown.length === 0}
		<p class="none">{t('picker.none')}</p>
	{:else if view === 'tiles'}
		<ul class="tiles">
			{#each shown as design (design.id)}
				{@const designSize = size(design)}
				<li class="tile">
					<span class="preview">
						{#if design.thumb_url}
							<img
								src={design.thumb_url}
								alt={design.name}
								loading="lazy"
								width={THUMB_MAX_PX}
								height={THUMB_MAX_PX}
							/>
						{:else}
							<Spline size={28} aria-hidden="true" />
						{/if}
					</span>
					<span class="bottom">
						<span class="text">
							<span class="name" title={design.name}>{design.name}</span>
							{#if designSize}<span class="size">{designSize}</span>{/if}
						</span>
						{#if design.files.length > 0}
							<ActionMenu
								items={fileItems(design)}
								label={t('detail.designs.files', { design: design.name })}
								align="auto"
							>
								{#snippet trigger({ props, open })}
									<IconButton
										{...props}
										icon={Download}
										label={t('detail.designs.files', { design: design.name })}
										variant={open ? 'accent' : 'outlined'}
										size={40}
									/>
								{/snippet}
							</ActionMenu>
						{/if}
					</span>
				</li>
			{/each}
		</ul>
	{:else}
		<div class="details">
			{#each shown as design (design.id)}
				<DesignItem {design} />
			{/each}
		</div>
	{/if}
</section>

<style>
	.designs-panel {
		display: flex;
		flex-direction: column;
		gap: 20px;
		min-width: 0;
	}

	.head {
		display: flex;
		align-items: baseline;
		gap: 12px;
	}

	.title {
		margin: 0;
		color: var(--text);
		font: 700 28px/1.3 var(--font-heading);
	}

	.count {
		color: var(--text-muted);
		font: 400 15px/1.3 var(--font-body);
	}

	.tools {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
	}

	.filter {
		flex: 0 1 320px;
		min-width: 200px;
	}

	.view-switch {
		display: flex;
		gap: 2px;
		padding: 3px;
		border-radius: 10px;
		background: var(--surface-sunken);
	}

	.segment {
		height: 38px;
		padding: 0 16px;
		border: 0;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--text-muted);
		font: 600 14px/1.3 var(--font-body);
		cursor: pointer;
	}

	.segment.active {
		background: var(--surface);
		box-shadow: var(--shadow-sm);
		color: var(--text);
	}

	.segment:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 1px;
	}

	.none {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.4 var(--font-body);
	}

	.tiles {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(128px, 1fr));
		gap: 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.tile {
		display: flex;
		flex-direction: column;
		gap: 6px;
		min-width: 0;
		padding: 8px;
		border: 1px solid var(--border);
		border-radius: 14px;
		background: var(--surface);
	}

	.tile:has(:global([aria-expanded='true'])) {
		padding: 7px;
		border: 2px solid var(--accent);
	}

	.preview {
		display: flex;
		align-items: center;
		justify-content: center;
		height: 96px;
		padding: 8px;
		border-radius: var(--radius-sm);
		background: var(--surface-sunken);
		color: var(--text-muted);
	}

	.preview img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.bottom {
		display: flex;
		align-items: center;
		gap: 4px;
		padding-left: 4px;
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		min-width: 0;
	}

	.size {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	/* Long design names often share a prefix, so the end of a name stays readable on two lines. */
	.name {
		display: -webkit-box;
		overflow: hidden;
		overflow-wrap: anywhere;
		color: var(--text);
		font: 600 14px/1.3 var(--font-body);
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
	}

	.size {
		color: var(--text-muted);
		font: 400 12px/1.3 var(--font-body);
	}

	.details {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(340px, 100%), 1fr));
		align-items: start;
		gap: 16px;
	}

	@media (min-width: 1200px) {
		.details {
			gap: 20px;
		}
	}
</style>
