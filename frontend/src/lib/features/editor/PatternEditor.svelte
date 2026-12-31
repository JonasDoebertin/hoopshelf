<script lang="ts">
	import { tick } from 'svelte';
	import type { Attachment } from 'svelte/attachments';
	import { MediaQuery } from 'svelte/reactivity';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import LayoutGrid from '@lucide/svelte/icons/layout-grid';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { LIBRARY_SUMMARY_DEPENDENCY } from '#lib/api/dependencies.js';
	import type { CategoryRef } from '#lib/api/editing.js';
	import type { PatternSummary } from '#lib/api/patterns.js';
	import type { components } from '#lib/api/schema.js';
	import type { ActionMenuItem } from '#lib/components/action-menu.js';
	import Badge from '#lib/components/Badge.svelte';
	import Banner from '#lib/components/Banner.svelte';
	import Button from '#lib/components/Button.svelte';
	import type { PickTarget } from '#lib/components/design-picker.js';
	import { isInstruction } from '#lib/components/instruction-files.js';
	import IconButton from '#lib/components/IconButton.svelte';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import StickyActionBar from '#lib/components/StickyActionBar.svelte';
	import ActionSheet from '#lib/features/ActionSheet.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import DeletePatternPrompt from '#lib/features/DeletePatternPrompt.svelte';
	import { isPlainClick, leavePage } from '#lib/features/detail/page-behind.svelte.js';
	import { formatBytes } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { patternPath } from '#lib/navigation.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import type { EditorMode } from './editor-mode.js';
	import CoverSection from './CoverSection.svelte';
	import { designIssue, isOnlyFile } from './design-status.js';
	import DesignsSection from './DesignsSection.svelte';
	import DetailsSection from './DetailsSection.svelte';
	import DuplicateFilesBanner from './DuplicateFilesBanner.svelte';
	import { fileActions } from './file-actions.js';
	import FilesSection from './FilesSection.svelte';
	import MoveFileDialog from './MoveFileDialog.svelte';
	import MoveFileSheet from './MoveFileSheet.svelte';
	import RenameFilePrompt from './RenameFilePrompt.svelte';
	import SplitDialog from './SplitDialog.svelte';
	import SplitQuestion from './SplitQuestion.svelte';

	type DesignOut = components['schemas']['DesignOut'];
	type FileOut = components['schemas']['FileOut'];

	type Props = {
		editor: Editor;
		categories: CategoryRef[];
		mode?: EditorMode;
		aiEnabled?: boolean;
	};

	let { editor, categories, mode = 'review', aiEnabled = false }: Props = $props();

	let busy = $state<'save' | 'later' | 'done' | null>(null);
	let confirmingDiscard = $state(false);
	let showingActions = $state(false);
	let splitting = $state(false);
	let keepingAsSet = $state(false);
	let pageHeading = $state<HTMLElement>();
	let moving = $state<{ file: FileOut; design: DesignOut | null; anchor: Element | null } | null>(
		null
	);
	let sheetFile = $state<{ file: FileOut; design: DesignOut | null } | null>(null);
	let fileToRename = $state<FileOut | null>(null);
	let fileToDelete = $state<FileOut | null>(null);
	let confirmingFileDelete = $state(false);
	let deletingFile = $state(false);

	const headingIds = $props.id();
	const designHeadingId = (designId: number) => `${headingIds}-design-${designId}`;
	const filesHeadingId = `${headingIds}-files`;
	const otherFilesHeadingId = `${headingIds}-other-files`;
	const designsHeadingId = `${headingIds}-designs`;

	const phone = new MediaQuery('max-width: 639px');
	const pattern = $derived(editor.pattern);
	const editing = $derived(mode === 'edit');
	const heading = $derived(editing ? t('edit.title') : t('review.title'));
	const patternHref = $derived(resolve('/patterns/[id]', { id: String(pattern.id) }));
	/** Duplicates matter while she decides about an upload, not once the pattern is saved. */
	const hasDuplicates = $derived(!editing && pattern.duplicate_matches.length > 0);
	const fileCount = $derived(t('editor.fileCount', { count: pattern.zip_file_count }));
	const zipLabel = $derived(
		pattern.zips.length === 1
			? pattern.zips[0].name
			: t('editor.zipCount', { count: pattern.zips.length })
	);
	const source = $derived(t('editor.source', { zip: zipLabel, files: fileCount }));
	const phoneSubtitle = $derived.by(() => {
		if (!editing) return t('editor.phoneSubtitle', { zip: zipLabel });
		return pattern.zips.length === 1 ? zipLabel : source;
	});
	const canSplit = $derived(pattern.designs.length > 1);
	const phoneActions = $derived<ActionMenuItem[]>([
		...(canSplit
			? [{ label: t('split.openPattern'), icon: LayoutGrid, onselect: () => (splitting = true) }]
			: []),
		...(!editing && hasDuplicates
			? [{ label: t('editor.later'), onselect: () => void finishLater() }]
			: []),
		...(!editing && !hasDuplicates
			? [
					{
						label: t('editor.discard'),
						icon: Trash2,
						tone: 'danger' as const,
						onselect: () => (confirmingDiscard = true)
					}
				]
			: [])
	]);

	const deleteFileText = $derived.by(() => {
		const files = [...pattern.designs.flatMap((design) => design.files), ...pattern.other_files];
		const [first, second] = (fileToDelete?.companion_ids ?? []).map(
			(id) => files.find((file) => file.id === id)?.name ?? ''
		);
		if (second) return t('editor.deleteFilePrompt.textWithTwoCompanions', { first, second });
		if (first) return t('editor.deleteFilePrompt.textWithCompanion', { companion: first });
		return fileToDelete?.is_added
			? t('editor.deleteFilePrompt.textAdded')
			: t('editor.deleteFilePrompt.text');
	});

	const nameOf = (design: DesignOut) => editor.designName(design.id);

	function actionsFor(file: FileOut, design: DesignOut | null): ActionMenuItem[] {
		const designCount = pattern.designs.length;
		return fileActions(file, {
			canMoveToDesign: design || isInstruction(file) ? designCount > 1 : designCount > 0,
			inDesign: design !== null,
			onmovetodesign: () => startMoving(file, design),
			onleavedesign: () => void moveFile(file, null),
			onrename: () => (fileToRename = file),
			ondelete: () => askToDeleteFile(file)
		});
	}

	/** The menu she picked "Move to design…" from gave focus back to its trigger. */
	function startMoving(file: FileOut, design: DesignOut | null) {
		moving = { file, design, anchor: document.activeElement };
	}

	function moveTo(file: FileOut, target: PickTarget) {
		void moveFile(file, target === 'other' ? null : target);
	}

	function likelyMatchOf(design: DesignOut | null): DesignOut | null {
		return pattern.designs.find(({ id }) => id === design?.likely_match_design_id) ?? null;
	}

	function sheetText(file: FileOut, design: DesignOut | null): string {
		const match = likelyMatchOf(design);
		if (design && match && isOnlyFile(design, file)) {
			return t('fileSheet.onlyFile', { design: nameOf(design), match: nameOf(match) });
		}
		const group = design ? nameOf(design) : sectionOf(file);
		return t('fileSheet.in', { group, size: formatBytes(file.size_bytes) });
	}

	/** Where the page lists a file that is in no design. */
	function sectionOf(file: FileOut): string {
		return isInstruction(file) ? t('editor.files.instructions') : t('editor.files.other');
	}

	/**
	 * The row she moved leaves its list, so focus follows it to the heading of its new place,
	 * or to the designs heading while a filter hides that place.
	 */
	async function moveFile(file: FileOut, designId: number | null) {
		if (!(await editor.moveFile(file.id, designId))) return;
		await tick();
		const headingOutside = isInstruction(file) ? filesHeadingId : otherFilesHeadingId;
		const heading = designId === null ? headingOutside : designHeadingId(designId);
		(document.getElementById(heading) ?? document.getElementById(designsHeadingId))?.focus();
	}

	/**
	 * While a file change is stored, a column takes no clicks and no keys except Tab, so no
	 * second change can start. Focus stays where it is; text fields keep taking what she types.
	 */
	const holdWhileStoring: Attachment<HTMLElement> = (column) => {
		const hold = (event: Event) => {
			if (!editor.changingFiles) return;
			if (event instanceof KeyboardEvent && (event.key === 'Tab' || isTextField(event.target)))
				return;
			event.preventDefault();
			event.stopPropagation();
		};
		column.addEventListener('click', hold, true);
		column.addEventListener('keydown', hold, true);
		return () => {
			column.removeEventListener('click', hold, true);
			column.removeEventListener('keydown', hold, true);
		};
	};

	function isTextField(target: EventTarget | null): boolean {
		return target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement;
	}

	function askToDeleteFile(file: FileOut) {
		fileToDelete = file;
		confirmingFileDelete = true;
	}

	async function deleteFile() {
		if (!fileToDelete) return;
		deletingFile = true;
		try {
			if (await editor.deleteFile(fileToDelete.id)) confirmingFileDelete = false;
		} finally {
			deletingFile = false;
		}
	}

	/** A navigation that fails or that another one replaces leaves her here to try again. */
	function stayHere() {}

	async function saveToLibrary() {
		busy = 'save';
		try {
			if (await editor.save()) await leavePage(patternHref).catch(stayHere);
		} finally {
			busy = null;
		}
	}

	async function finishLater() {
		busy = 'later';
		try {
			if (await editor.flush()) await goto(resolve('/to-review')).catch(stayHere);
		} finally {
			busy = null;
		}
	}

	/** Edits are stored as she makes them; "Done" waits for the last one and shows the pattern. */
	async function finishEditing() {
		if (busy !== null) return;
		busy = 'done';
		if (!(await editor.flush())) {
			busy = null;
			return;
		}
		// "Done" stays busy until the pattern page replaces this one: a second tap must not go back twice.
		// A navigation that fails or that another one replaces leaves her here to tap again.
		await leavePage(patternHref, {
			pageBehind: page.state.patternBehind,
			refresh: [LIBRARY_SUMMARY_DEPENDENCY]
		}).catch(() => {
			busy = null;
		});
	}

	function backToPattern(event: MouseEvent) {
		if (!isPlainClick(event)) return;
		event.preventDefault();
		void finishEditing();
	}

	/** The question goes away with its buttons, so focus returns to the top of the page. */
	async function keepAsSet() {
		keepingAsSet = true;
		try {
			if (!(await editor.keepAsSet())) return;
		} finally {
			keepingAsSet = false;
		}
		await tick();
		pageHeading?.focus({ preventScroll: true });
	}

	/** The set she was on is gone, so its page does not stay in the history. */
	async function showNewPatterns(patterns: PatternSummary[]) {
		splitting = false;
		toasts.show(t('split.done', { count: patterns.length }));
		await leavePage(resolve('/to-review')).catch(stayHere);
	}

	function announceTakenOut(taken: PatternSummary) {
		splitting = false;
		toasts.show(t('split.takenOut', { title: taken.title }), {
			// eslint-disable-next-line svelte/no-navigation-without-resolve -- the app is served from the root
			action: { label: t('split.openNew'), run: () => void goto(patternPath(taken)) }
		});
	}

	async function discard(): Promise<boolean> {
		if (!(await editor.discard())) return false;
		await goto(resolve('/to-review')).catch(stayHere);
		return true;
	}
</script>

{#snippet moreActions()}
	<IconButton
		icon={Ellipsis}
		label={t('editor.moreActions')}
		variant="plain"
		aria-haspopup="dialog"
		onclick={() => (showingActions = true)}
	/>
{/snippet}

<PhonePageHeader
	title={heading}
	subtitle={phoneSubtitle}
	backHref={editing ? patternHref : resolve('/to-review')}
	onback={editing ? backToPattern : undefined}
	actions={phoneActions.length > 0 ? moreActions : undefined}
/>

<div class="pattern-editor">
	<header class="header">
		<div class="head-text">
			<div class="head-row">
				<h1 class="title" tabindex="-1" bind:this={pageHeading}>{heading}</h1>
				{#if pattern.status === 'to_review'}
					<Badge tone="review">{t('pattern.toReview')}</Badge>
				{/if}
			</div>
			<p class="source">{source}</p>
		</div>
		<div class="actions">
			{#if editing}
				<Button loading={busy === 'done'} onclick={finishEditing}>{t('edit.done')}</Button>
			{:else}
				<span class="discard">
					<Button
						type="ghost"
						icon={Trash2}
						disabled={busy !== null}
						aria-label={t('editor.discard')}
						onclick={() => (confirmingDiscard = true)}
					>
						<span class="discard-label">{t('editor.discard')}</span>
					</Button>
				</span>
				<Button
					type="secondary"
					loading={busy === 'later'}
					disabled={busy === 'save'}
					onclick={finishLater}
				>
					{t('editor.later')}
				</Button>
				<Button loading={busy === 'save'} disabled={busy === 'later'} onclick={saveToLibrary}>
					{hasDuplicates ? t('editor.saveAnyway') : t('editor.save')}
				</Button>
			{/if}
		</div>
	</header>

	{#if hasDuplicates}
		<div class="warnings">
			<DuplicateFilesBanner matches={pattern.duplicate_matches} phone={phone.current} />
		</div>
	{/if}

	<div class="columns" class:asking={pattern.asks_to_split}>
		{#if pattern.asks_to_split}
			<div class="question">
				<SplitQuestion
					motifCount={pattern.motifs.length}
					keeping={keepingAsSet}
					onkeep={keepAsSet}
					onsplit={() => (splitting = true)}
				/>
			</div>
		{/if}
		<div class="details">
			<DetailsSection {editor} {categories} showTitleOrigin={!editing} {aiEnabled} />
		</div>
		<div class="side">
			<CoverSection {editor} phone={phone.current} />
			{#if !editing}
				<span class="later-note"><Banner tone="info">{t('editor.laterNote')}</Banner></span>
			{/if}
		</div>
		<div
			class="designs"
			class:storing={editor.changingFiles}
			aria-busy={editor.changingFiles}
			{@attach holdWhileStoring}
		>
			<DesignsSection
				{editor}
				phone={phone.current}
				showDuplicates={!editing}
				headingId={designHeadingId}
				sectionHeadingId={designsHeadingId}
				fileActions={actionsFor}
				onsplit={canSplit && !phone.current ? () => (splitting = true) : undefined}
				onfileactions={phone.current
					? (file: FileOut, design: DesignOut) => (sheetFile = { file, design })
					: undefined}
			/>
		</div>
		<div
			class="files"
			class:storing={editor.changingFiles}
			aria-busy={editor.changingFiles}
			{@attach holdWhileStoring}
		>
			<FilesSection
				{editor}
				phone={phone.current}
				headingId={filesHeadingId}
				otherHeadingId={otherFilesHeadingId}
				fileActions={(file: FileOut) => actionsFor(file, null)}
				onfileactions={phone.current
					? (file: FileOut) => (sheetFile = { file, design: null })
					: undefined}
			/>
		</div>
	</div>

	{#if phone.current}
		<StickyActionBar>
			{#if editing}
				<Button wide loading={busy === 'done'} onclick={finishEditing}>{t('edit.done')}</Button>
			{:else if hasDuplicates}
				<span class="discard">
					<Button
						type="secondary"
						icon={Trash2}
						wide
						disabled={busy !== null}
						onclick={() => (confirmingDiscard = true)}
					>
						{t('editor.discard')}
					</Button>
				</span>
			{:else}
				<span class="later">
					<Button
						type="secondary"
						wide
						loading={busy === 'later'}
						disabled={busy === 'save'}
						onclick={finishLater}
					>
						{t('editor.later')}
					</Button>
					<span class="later-caption">{t('editor.laterNoteShort')}</span>
				</span>
			{/if}
			{#if !editing}
				<Button wide loading={busy === 'save'} disabled={busy === 'later'} onclick={saveToLibrary}>
					{hasDuplicates ? t('editor.saveAnyway') : t('editor.phoneSave')}
				</Button>
			{/if}
		</StickyActionBar>
	{/if}
</div>

{#if showingActions}
	<ActionSheet
		title={editor.title}
		actions={phoneActions}
		onclose={() => (showingActions = false)}
	/>
{/if}

{#if splitting}
	<SplitDialog
		{editor}
		onclose={() => (splitting = false)}
		onsplit={(patterns: PatternSummary[]) => void showNewPatterns(patterns)}
		ontakenout={announceTakenOut}
	/>
{/if}

{#if sheetFile}
	{@const { file, design } = sheetFile}
	<ActionSheet
		title={file.name}
		fileTitle
		text={sheetText(file, design)}
		actions={actionsFor(file, design)}
		suggestFirst={likelyMatchOf(design) !== null && isOnlyFile(design ?? undefined, file)}
		onclose={() => (sheetFile = null)}
	/>
{/if}

{#if moving}
	{@const { file, design, anchor } = moving}
	{@const match = likelyMatchOf(design)}
	{@const picker = {
		title: t('editor.move.title', { file: file.name }),
		designs: pattern.designs,
		nameOf,
		currentDesignId: design?.id ?? null,
		forInstruction: isInstruction(file),
		currentEmptiesOut: isOnlyFile(design ?? undefined, file),
		likelyMatchId: match?.id ?? null,
		likelyMatchNote: match ? designIssue(match) : null,
		onmove: (target: PickTarget) => moveTo(file, target),
		onclose: () => (moving = null)
	}}
	{#if phone.current}
		<MoveFileSheet {...picker} />
	{:else}
		<MoveFileDialog {...picker} {anchor} />
	{/if}
{/if}

<DeletePatternPrompt
	bind:open={confirmingDiscard}
	title={editor.title}
	designCount={pattern.design_count}
	fileCount={pattern.file_count}
	zips={pattern.zips}
	ondelete={discard}
/>

{#if fileToRename}
	<RenameFilePrompt {editor} file={fileToRename} onclose={() => (fileToRename = null)} />
{/if}

<ConfirmPrompt
	bind:open={confirmingFileDelete}
	tone="danger"
	title={t('editor.deleteFilePrompt.title', { name: fileToDelete?.name ?? '' })}
	text={deleteFileText}
	confirmLabel={t('editor.file.delete')}
	cancelLabel={t('common.cancel')}
	confirming={deletingFile}
	onconfirm={deleteFile}
/>

<style>
	.storing {
		cursor: progress;
		opacity: 0.6;
	}

	.storing > :global(*) {
		pointer-events: none;
	}

	.pattern-editor {
		display: flex;
		flex-direction: column;
	}

	.header {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 16px;
		padding: 16px 24px;
		border-bottom: 1px solid var(--border);
		background: var(--surface);
	}

	.head-text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
	}

	.head-row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 12px;
	}

	.title {
		margin: 0;
		color: var(--text);
		font: 700 22px/1.3 var(--font-heading);
	}

	.title:focus {
		outline: none;
	}

	.source {
		margin: 0;
		overflow-wrap: anywhere;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 16px;
	}

	.discard :global(.button) {
		color: var(--danger);
	}

	.discard :global(.button:hover:not(:disabled)) {
		background: var(--danger-soft);
	}

	.warnings {
		display: flex;
		flex-direction: column;
		gap: 12px;
		padding: 16px 24px 0;
	}

	.columns {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		grid-template-areas:
			'details'
			'side'
			'designs'
			'files';
		align-items: start;
		gap: 24px;
		padding: 24px 24px 48px;
	}

	.columns.asking {
		grid-template-areas:
			'question'
			'side'
			'details'
			'designs'
			'files';
	}

	.question {
		grid-area: question;
		min-width: 0;
	}

	.details {
		grid-area: details;
	}

	.side {
		display: flex;
		flex-direction: column;
		gap: 20px;
		grid-area: side;
	}

	.designs {
		grid-area: designs;
	}

	.files {
		grid-area: files;
	}

	.details,
	.designs,
	.files {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	@media (min-width: 640px) and (max-width: 1199px) {
		.columns {
			grid-template-areas:
				'side'
				'details'
				'designs'
				'files';
		}

		.discard-label {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip-path: inset(50%);
			white-space: nowrap;
		}

		.discard :global(.button) {
			padding: 0 12px;
		}
	}

	@media (min-width: 1200px) {
		.header {
			padding: 20px 48px;
		}

		.title {
			font-size: 26px;
		}

		.warnings {
			padding: 16px 48px 0;
		}

		.columns {
			grid-template-columns: minmax(0, 1fr) 420px;
			grid-template-areas:
				'details side'
				'designs side'
				'files side';
			grid-template-rows: auto auto 1fr;
			column-gap: 32px;
			row-gap: 32px;
			padding: 32px 48px 64px;
		}

		.columns.asking {
			grid-template-areas:
				'question side'
				'details side'
				'designs side'
				'files side';
			grid-template-rows: auto auto auto 1fr;
		}

		.side {
			grid-row: 1 / span 3;
		}

		.asking .side {
			grid-row: 1 / span 4;
		}
	}

	.later-caption {
		display: block;
		margin-top: 6px;
		color: var(--text-muted);
		font: 400 12px/1.3 var(--font-body);
		text-align: center;
	}

	.later {
		display: flex;
		flex-direction: column;
	}

	@media (max-width: 639px) {
		.actions,
		.later-note {
			display: none;
		}

		.header {
			position: absolute;
			width: 1px;
			height: 1px;
			padding: 0;
			overflow: hidden;
			clip-path: inset(50%);
			white-space: nowrap;
		}

		.columns {
			grid-template-areas:
				'side'
				'details'
				'designs'
				'files';
		}

		.warnings {
			padding: 16px 16px 0;
		}

		.columns {
			gap: 24px;
			padding: 16px 16px 32px;
		}
	}
</style>
