<script lang="ts">
	import { SvelteSet } from 'svelte/reactivity';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronUp from '@lucide/svelte/icons/chevron-up';
	import MessageSquare from '@lucide/svelte/icons/message-square';
	import Pencil from '@lucide/svelte/icons/pencil';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
	import type { components } from '#lib/api/schema.js';
	import ActionMenu from '#lib/components/ActionMenu.svelte';
	import { FILE_MENU_WIDTH, type ActionMenuItem } from '#lib/components/action-menu.js';
	import { companionPositions } from '#lib/components/companion-files.js';
	import DesignListRow from '#lib/components/DesignListRow.svelte';
	import Field from '#lib/components/Field.svelte';
	import FileChip, { type FileChipState } from '#lib/components/FileChip.svelte';
	import FileRow from '#lib/components/FileRow.svelte';
	import FilterChip from '#lib/components/FilterChip.svelte';
	import {
		documentType,
		isInstruction,
		type InstructionOut
	} from '#lib/components/instruction-files.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import DesignCommentPrompt from './DesignCommentPrompt.svelte';
	import {
		designChips,
		designIssue,
		designSpecs,
		isLoneFlagged,
		needsChipsBelow,
		type DesignChip
	} from './design-status.js';
	import NeedsLookBanner from './NeedsLookBanner.svelte';

	type DesignOut = components['schemas']['DesignOut'];
	type FileOut = components['schemas']['FileOut'];

	type Props = {
		editor: Editor;
		/** Chips on laptop and tablet; rows that open to show their files on the phone. */
		layout: 'chips' | 'collapsible';
		/** The filter field and chips of a large set (D-60). */
		withFilters: boolean;
		headingId: (designId: number) => string;
		/** The title of the library pattern that holds the same files, per design. */
		duplicateOf: Map<number, string>;
		fileActions: (file: FileOut, design: DesignOut) => ActionMenuItem[];
		/** Offers the actions of a file in a sheet; without it they open as a menu. */
		onfileactions?: (file: FileOut, design: DesignOut) => void;
	};

	let { editor, layout, withFilters, headingId, duplicateOf, fileActions, onfileactions }: Props =
		$props();

	let query = $state('');
	let needsLookOnly = $state(false);
	let renamingId = $state<number | null>(null);
	let commentingId = $state<number | null>(null);
	const expanded = new SvelteSet<number>();
	const id = $props.id();
	const filesId = (designId: number) => `${id}-files-${designId}`;

	const pattern = $derived(editor.pattern);
	const designs = $derived(pattern.designs);
	const chipsBelow = $derived(layout === 'chips' && needsChipsBelow(designs, pattern.formats));
	const needsLookCount = $derived(pattern.needs_look_count);
	const showsNeedsLook = $derived(needsLookOnly && needsLookCount > 0);
	const nameOf = (design: DesignOut) => editor.designName(design.id);

	// A filter that matched nothing for a while must not engage again by itself later.
	$effect.pre(() => {
		if (needsLookCount === 0) needsLookOnly = false;
	});

	/** The design she renames stays in the list, even when the name she types does not match. */
	const shown = $derived.by(() => {
		const needle = query.trim().toLocaleLowerCase();
		return designs.filter(
			(design) =>
				design.id === renamingId ||
				((!showsNeedsLook || design.needs_look) &&
					nameOf(design).toLocaleLowerCase().includes(needle))
		);
	});

	/** Instructions never need a look, even in a design that does. */
	function needsLook(file: FileOut, design: DesignOut): boolean {
		if (isInstruction(file)) return false;
		return isLoneFlagged(design) || design.duplicate_formats.includes(file.format ?? '');
	}

	function toggle(designId: number) {
		if (expanded.has(designId)) expanded.delete(designId);
		else expanded.add(designId);
	}

	function rowActions(design: DesignOut): ActionMenuItem[] {
		const rename = {
			label: t('designItem.rename'),
			icon: Pencil,
			onselect: () => (renamingId = design.id)
		};
		const comment = {
			label: editor.designComment(design.id)
				? t('designList.editComment')
				: t('designItem.addComment'),
			icon: MessageSquare,
			onselect: () => (commentingId = design.id)
		};
		if (layout === 'collapsible') return [rename, comment];
		const open = expanded.has(design.id);
		return [
			rename,
			comment,
			{
				label: open ? t('designList.hideFiles') : t('designList.showFiles'),
				icon: open ? ChevronUp : ChevronDown,
				onselect: () => toggle(design.id)
			}
		];
	}
</script>

{#snippet chip(design: DesignOut, entry: DesignChip)}
	{@const [file] = entry.files}
	{#if entry.state === 'missing' || !file}
		<FileChip format={entry.format} state="missing" />
	{:else if entry.files.length > 1}
		<FileChip
			format={entry.format}
			state={expanded.has(design.id) ? 'open' : 'flagged'}
			count={entry.files.length}
			aria-expanded={expanded.has(design.id)}
			aria-controls={expanded.has(design.id) ? filesId(design.id) : undefined}
			onclick={() => toggle(design.id)}
		/>
	{:else}
		{@render menuChip(design, file, entry.format, entry.state)}
	{/if}
{/snippet}

{#snippet instructionChip(design: DesignOut, instruction: InstructionOut)}
	{@render menuChip(design, instruction, documentType(instruction), 'instruction')}
{/snippet}

{#snippet menuChip(design: DesignOut, file: FileOut, format: string, state: FileChipState)}
	<ActionMenu
		items={fileActions(file, design)}
		label={t('fileRow.actions', { file: file.name })}
		align="start"
		width={FILE_MENU_WIDTH}
	>
		{#snippet trigger({ props, open })}
			<FileChip {...props} {format} {state} {open} fileName={file.name} />
		{/snippet}
	</ActionMenu>
{/snippet}

<div class="large-set-designs {layout}" class:chips-below={chipsBelow}>
	{#if withFilters && needsLookCount > 0}
		<NeedsLookBanner
			{designs}
			{needsLookCount}
			{nameOf}
			onshow={layout === 'chips' ? () => (needsLookOnly = true) : undefined}
		/>
	{/if}

	{#if withFilters}
		<div class="filters">
			{#if layout === 'chips'}
				<span class="filter-field">
					<Field
						kind="search"
						label={t('designs.filter')}
						placeholder={t('designs.filterPlaceholder')}
						bind:value={query}
					/>
				</span>
			{/if}
			<span class="filter-chips">
				<FilterChip active={!showsNeedsLook} onclick={() => (needsLookOnly = false)}>
					{t('designs.all', { count: designs.length })}
				</FilterChip>
				{#if needsLookCount > 0}
					<FilterChip
						active={showsNeedsLook}
						icon={TriangleAlert}
						iconTone="warning"
						onclick={() => (needsLookOnly = true)}
					>
						{t('designs.needsLook', { count: needsLookCount })}
					</FilterChip>
				{/if}
			</span>
			{#if layout === 'chips'}
				<p class="hint">{t('designs.hint')}</p>
			{/if}
		</div>
	{/if}

	<ul class="rows">
		{#each shown as design (design.id)}
			{@const issue = designIssue(design, duplicateOf.get(design.id) ?? null)}
			<li>
				<DesignListRow
					{design}
					{layout}
					{chipsBelow}
					name={nameOf(design)}
					note={issue ?? designSpecs(design)}
					flagged={issue !== null}
					headingId={headingId(design.id)}
					filesId={filesId(design.id)}
					expanded={expanded.has(design.id)}
					renaming={renamingId === design.id}
					actions={rowActions(design)}
					onrename={(name: string) => editor.renameDesign(design.id, name)}
					onrenamestart={() => {
						renamingId = design.id;
						editor.focusField(`design-name:${design.id}`);
					}}
					onrenameend={() => {
						renamingId = null;
						void editor.blurField(`design-name:${design.id}`);
					}}
				>
					{#snippet chips()}
						{#each designChips(design, pattern.formats) as entry (entry.format)}
							{@render chip(design, entry)}
						{/each}
						{#each design.instructions as instruction (instruction.id)}
							{@render instructionChip(design, instruction)}
						{/each}
					{/snippet}
					{#snippet files()}
						{@const companions = companionPositions(design.files)}
						<ul class="files">
							{#each [...design.files, ...design.instructions] as file (file.id)}
								<li>
									<FileRow
										{file}
										flagged={needsLook(file, design)}
										companion={companions.get(file.id)}
										showSize={layout === 'chips'}
										actions={onfileactions ? undefined : fileActions(file, design)}
										onactions={onfileactions ? () => onfileactions(file, design) : undefined}
									/>
								</li>
							{/each}
						</ul>
					{/snippet}
				</DesignListRow>
			</li>
		{/each}
	</ul>

	{#if withFilters && shown.length < designs.length}
		<p class="showing">
			{t('designs.showing', { shown: shown.length, total: designs.length })}
		</p>
	{/if}
</div>

{#if commentingId !== null}
	<DesignCommentPrompt {editor} designId={commentingId} onclose={() => (commentingId = null)} />
{/if}

<style>
	.large-set-designs {
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.filters {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px;
	}

	.filter-field {
		flex: 0 1 240px;
		min-width: 200px;
	}

	.filter-chips {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
	}

	.hint {
		flex: 1 1 auto;
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
		text-align: right;
	}

	.rows {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(100%, 400px), 1fr));
		gap: 8px 16px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.chips-below .rows {
		grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
	}

	.collapsible .rows {
		grid-template-columns: minmax(0, 1fr);
		gap: 10px;
	}

	.files {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.files :global(.file-row) {
		padding-left: 8px;
	}

	.showing {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
		text-align: center;
	}
</style>
