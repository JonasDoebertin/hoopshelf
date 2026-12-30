<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import FileArchive from '@lucide/svelte/icons/file-archive';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { resolve } from '$app/paths';
	import { formatDownloadHref } from '#lib/api/downloads.js';
	import type { PatternDetail } from '#lib/api/patterns.js';
	import type { ActionMenuItem } from '#lib/components/action-menu.js';
	import Badge from '#lib/components/Badge.svelte';
	import Button from '#lib/components/Button.svelte';
	import Field from '#lib/components/Field.svelte';
	import { companionPositions } from '#lib/components/companion-files.js';
	import FileRow from '#lib/components/FileRow.svelte';
	import InstructionList from '#lib/components/InstructionList.svelte';
	import InstructionRows from '#lib/components/InstructionRows.svelte';
	import IconButton from '#lib/components/IconButton.svelte';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import StickyActionBar from '#lib/components/StickyActionBar.svelte';
	import ActionSheet from '#lib/features/ActionSheet.svelte';
	import DeletePatternPrompt from '#lib/features/DeletePatternPrompt.svelte';
	import { formatBytes } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { backToLibrary } from './back-to-library.svelte.js';
	import { deletePatternAndLeave } from './delete-pattern.js';
	import type { DetailSection as Section } from './detail-place.svelte.js';
	import { filterDesigns, isLargeSet } from './designs-view.js';
	import { announceDownload, downloadFileCount, splitDownloads } from './download-choice.js';
	import PhoneDesignRow from './PhoneDesignRow.svelte';
	import PhoneGallery from './PhoneGallery.svelte';

	type Props = {
		pattern: PatternDetail;
		section?: Section;
		/** What she typed to filter the designs of a large set. */
		query?: string;
	};

	let { pattern, section = $bindable('designs'), query = $bindable('') }: Props = $props();

	let tabElements = $state<HTMLButtonElement[]>([]);
	let showingActions = $state(false);
	let confirmingDelete = $state(false);

	const goBack = backToLibrary();
	const ids = $props.id();
	const editHref = $derived(resolve('/patterns/[id]/edit', { id: String(pattern.id) }));
	const meta = $derived(
		[pattern.category?.name, pattern.tags.join(', ')].filter(Boolean).join(' · ')
	);
	const hasDownloads = $derived(pattern.downloads.length > 0);
	const { preferred, primary, others } = $derived(splitDownloads(pattern.downloads));
	const largeSet = $derived(isLargeSet(pattern.designs.length));
	const shownDesigns = $derived(largeSet ? filterDesigns(pattern.designs, query) : pattern.designs);
	const companions = $derived(companionPositions(pattern.other_files));
	const notes = $derived(pattern.notes.trim());
	const designInstructions = $derived(
		pattern.designs.flatMap((design) =>
			design.instructions.map((instruction) => ({
				instruction,
				name: design.name,
				note: instruction.name
			}))
		)
	);
	const hasInstructions = $derived(
		pattern.instructions.length > 0 || designInstructions.length > 0
	);

	const sections = $derived<{ id: Section; label: string }[]>([
		{ id: 'designs', label: t('detail.tabs.designs', { count: pattern.designs.length }) },
		{ id: 'notes', label: t('detail.tabs.notes') },
		{ id: 'instructions', label: t('detail.tabs.instructions') }
	]);

	const originalZips = $derived<ActionMenuItem[]>(
		pattern.zips.length === 1
			? [
					{
						label: t('detail.originalZip'),
						icon: FileArchive,
						href: pattern.zips[0].download_url
					}
				]
			: pattern.zips.map((zip, index) => ({
					label: zip.name,
					detail: formatBytes(zip.size_bytes),
					icon: Download,
					href: zip.download_url,
					groupHeading: index === 0 ? t('detail.originalZips') : undefined
				}))
	);

	const moreActions = $derived<ActionMenuItem[]>([
		...others.map((entry) => ({
			label: entry.format,
			detail: t('detail.downloadDetail', {
				files: downloadFileCount(entry),
				size: formatBytes(entry.total_bytes)
			}),
			icon: Download,
			href: formatDownloadHref(pattern.id, entry.format),
			onselect: () => announceDownload(pattern.title, entry)
		})),
		...originalZips,
		{
			label: t('detail.delete'),
			icon: Trash2,
			tone: 'danger',
			separated: originalZips.length > 1,
			onselect: () => (confirmingDelete = true)
		}
	]);

	const tabId = (id: Section) => `${ids}-tab-${id}`;
	const panelId = (id: Section) => `${ids}-panel-${id}`;

	/** Arrow keys move along the tabs and wrap around; Home and End jump to the ends. */
	function moveBetweenTabs(event: KeyboardEvent, position: number) {
		const last = sections.length - 1;
		const targets: Record<string, number> = {
			ArrowLeft: position === 0 ? last : position - 1,
			ArrowRight: position === last ? 0 : position + 1,
			Home: 0,
			End: last
		};
		if (!(event.key in targets)) return;
		event.preventDefault();
		const target = targets[event.key];
		section = sections[target].id;
		tabElements[target]?.focus();
	}
</script>

<div class="phone-detail-view">
	<PhonePageHeader backHref={resolve('/')} backLabel={t('nav.library')} onback={goBack}>
		{#snippet actions()}
			<IconButton icon={Pencil} label={t('detail.edit')} variant="plain" href={editHref} />
			<IconButton
				icon={Ellipsis}
				label={t('detail.moreActions')}
				variant="plain"
				aria-haspopup="dialog"
				onclick={() => (showingActions = true)}
			/>
		{/snippet}
	</PhonePageHeader>

	<article class="content" aria-labelledby="{ids}-title">
		<PhoneGallery images={pattern.images} designs={pattern.designs} title={pattern.title} />

		<div class="title-block">
			<h1 class="title" id="{ids}-title">{pattern.title}</h1>
			{#if meta}<p class="meta">{meta}</p>{/if}
		</div>

		<div class="tabs" role="tablist" aria-label={t('detail.tabs.label')}>
			{#each sections as { id, label }, position (id)}
				<button
					bind:this={tabElements[position]}
					type="button"
					role="tab"
					class="tab touch-target"
					id={tabId(id)}
					aria-controls={panelId(id)}
					aria-selected={section === id}
					tabindex={section === id ? 0 : -1}
					onclick={() => (section = id)}
					onkeydown={(event) => moveBetweenTabs(event, position)}
				>
					{label}
				</button>
			{/each}
		</div>

		<div
			class="panel"
			role="tabpanel"
			id={panelId('designs')}
			aria-labelledby={tabId('designs')}
			hidden={section !== 'designs'}
		>
			{#if largeSet}
				<Field
					kind="search"
					label={t('designs.filter')}
					placeholder={t('detail.designs.filterPlaceholder')}
					bind:value={query}
				/>
			{/if}
			{#if shownDesigns.length > 0}
				<ul class="designs">
					{#each shownDesigns as design (design.id)}
						<li><PhoneDesignRow {design} /></li>
					{/each}
				</ul>
			{:else if largeSet}
				<p class="empty">{t('picker.none')}</p>
			{:else if pattern.other_files.length === 0}
				<p class="empty">{t('detail.noDesigns')}</p>
			{/if}
			{#if pattern.other_files.length > 0}
				<section class="other-files" aria-labelledby="{ids}-other">
					<h2 class="section-title" id="{ids}-other">{t('editor.files.other')}</h2>
					<ul class="file-list">
						{#each pattern.other_files as file (file.id)}
							<li><FileRow {file} companion={companions.get(file.id)} /></li>
						{/each}
					</ul>
				</section>
			{/if}
		</div>

		<div
			class="panel"
			role="tabpanel"
			id={panelId('notes')}
			aria-labelledby={tabId('notes')}
			tabindex="0"
			hidden={section !== 'notes'}
		>
			{#if notes}
				<p class="notes">{notes}</p>
			{:else}
				<p class="empty">{t('detail.noNotes')}</p>
			{/if}
		</div>

		<div
			class="panel"
			role="tabpanel"
			id={panelId('instructions')}
			aria-labelledby={tabId('instructions')}
			tabindex={hasInstructions ? undefined : 0}
			hidden={section !== 'instructions'}
		>
			{#if pattern.instructions.length > 0}
				<div class="docs"><InstructionList instructions={pattern.instructions} /></div>
			{/if}
			{#if designInstructions.length > 0}
				<section class="design-instructions">
					<h2 class="group-label" id="{ids}-design-instructions">
						{t('detail.instructionsOfDesigns')}
					</h2>
					<InstructionRows rows={designInstructions} labelledby="{ids}-design-instructions" />
				</section>
			{/if}
			{#if !hasInstructions}
				<p class="empty">{t('detail.noInstructions')}</p>
			{/if}
		</div>
	</article>

	{#if hasDownloads}
		<StickyActionBar>
			<div class="download">
				<Button
					icon={Download}
					wide
					href={formatDownloadHref(pattern.id, primary.format)}
					download
					onclick={() => announceDownload(pattern.title, primary)}
				>
					{t('detail.downloadAll', { format: primary.format })}
				</Button>
				<p class="download-detail">
					{#if !preferred}
						<Badge>{t('patternCard.noPreferred', { format: pattern.preferred_format })}</Badge>
					{/if}
					{t('detail.downloadDetail', {
						files: downloadFileCount(primary),
						size: formatBytes(primary.total_bytes)
					})}
				</p>
			</div>
		</StickyActionBar>
	{/if}
</div>

{#if showingActions}
	<ActionSheet
		title={pattern.title}
		actions={moreActions}
		onclose={() => (showingActions = false)}
	/>
{/if}

<DeletePatternPrompt
	bind:open={confirmingDelete}
	title={pattern.title}
	designCount={pattern.design_count}
	fileCount={pattern.file_count}
	zips={pattern.zips}
	ondelete={() => deletePatternAndLeave(pattern.id)}
/>

<style>
	.phone-detail-view {
		display: flex;
		flex: 1;
		flex-direction: column;
	}

	.content {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 14px;
		padding: 0 16px 16px;
	}

	.title-block {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.title {
		margin: 0;
		overflow-wrap: anywhere;
		color: var(--text);
		font: 700 28px/1.3 var(--font-heading);
	}

	.meta {
		margin: 0;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.tabs {
		display: flex;
		padding: 3px;
		border-radius: 10px;
		background: var(--surface-sunken);
	}

	.tab {
		flex: 1 1 0;
		min-width: 0;
		height: 40px;
		padding: 0 6px;
		border: 0;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--text-muted);
		font: 600 14px/1.3 var(--font-body);
		white-space: nowrap;
		cursor: pointer;
	}

	.tab[aria-selected='true'] {
		background: var(--surface);
		box-shadow: var(--shadow-sm);
		color: var(--text);
	}

	.tab:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 1px;
	}

	.panel {
		display: flex;
		flex-direction: column;
		gap: 14px;
	}

	.panel[hidden] {
		display: none;
	}

	.panel:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: var(--radius-sm);
	}

	.designs,
	.file-list {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.designs {
		gap: 14px;
	}

	.section-title {
		margin: 8px 0 4px;
		color: var(--text);
		font: 700 20px/1.3 var(--font-heading);
	}

	.docs {
		--document-page-height: 150px;
	}

	.design-instructions {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.docs + .design-instructions {
		padding-top: 6px;
	}

	.group-label {
		margin: 0;
		color: var(--text);
		font: 600 14px/1.4 var(--font-body);
	}

	.notes {
		margin: 0;
		padding: 18px;
		overflow-wrap: anywhere;
		border-radius: var(--radius-lg);
		background: var(--secondary);
		color: var(--text);
		font: 400 15px/1.5 var(--font-body);
		white-space: pre-line;
	}

	.empty {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.4 var(--font-body);
	}

	.download {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.download :global(.button) {
		height: 52px;
		font-size: 16px;
	}

	.download-detail {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px;
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}
</style>
