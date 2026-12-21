<script lang="ts">
	import { tick } from 'svelte';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import type { CategoryRef } from '#lib/api/editing.js';
	import type { components } from '#lib/api/schema.js';
	import Badge from '#lib/components/Badge.svelte';
	import Banner from '#lib/components/Banner.svelte';
	import Button from '#lib/components/Button.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import CoverSection from './CoverSection.svelte';
	import DesignsSection from './DesignsSection.svelte';
	import DetailsSection from './DetailsSection.svelte';
	import DuplicateFilesBanner from './DuplicateFilesBanner.svelte';
	import FilesSection from './FilesSection.svelte';
	import MoveFileDialog from './MoveFileDialog.svelte';

	type DesignOut = components['schemas']['DesignOut'];
	type FileOut = components['schemas']['FileOut'];

	type Props = {
		editor: Editor;
		categories: CategoryRef[];
	};

	let { editor, categories }: Props = $props();

	let busy = $state<'save' | 'later' | null>(null);
	let confirmingDiscard = $state(false);
	let discarding = $state(false);
	let moving = $state<{ file: FileOut; currentDesignId: number | null } | null>(null);
	let fileToDelete = $state<FileOut | null>(null);
	let confirmingFileDelete = $state(false);
	let deletingFile = $state(false);

	const headingIds = $props.id();
	const designHeadingId = (designId: number) => `${headingIds}-design-${designId}`;
	const otherFilesHeadingId = `${headingIds}-other-files`;

	const pattern = $derived(editor.pattern);
	const hasDuplicates = $derived(pattern.duplicate_matches.length > 0);
	const designCount = $derived(t('pattern.designs', { count: pattern.design_count }));
	const fileCount = $derived(t('editor.fileCount', { count: pattern.file_count }));

	function startMoving(file: FileOut, currentDesignId: number | null) {
		moving = { file, currentDesignId };
	}

	function moveTo(designId: number) {
		if (moving) void moveFile(moving.file, designId);
	}

	/** The row she moved leaves its list, so focus follows it to the heading of its new place. */
	async function moveFile(file: FileOut, designId: number | null) {
		if (!(await editor.moveFile(file.id, designId))) return;
		await tick();
		const heading = designId === null ? otherFilesHeadingId : designHeadingId(designId);
		document.getElementById(heading)?.focus();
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

	async function saveToLibrary() {
		busy = 'save';
		try {
			if (await editor.save()) {
				await goto(resolve('/patterns/[id]', { id: String(pattern.id) }));
			}
		} finally {
			busy = null;
		}
	}

	async function finishLater() {
		busy = 'later';
		try {
			if (await editor.flush()) await goto(resolve('/'));
		} finally {
			busy = null;
		}
	}

	async function discard() {
		discarding = true;
		try {
			if (await editor.discard()) {
				confirmingDiscard = false;
				await goto(resolve('/'));
			}
		} finally {
			discarding = false;
		}
	}
</script>

<div class="pattern-editor">
	<header class="header">
		<div class="head-text">
			<div class="head-row">
				<h1 class="title">{t('review.title')}</h1>
				{#if pattern.status === 'to_review'}
					<Badge tone="review">{t('pattern.toReview')}</Badge>
				{/if}
			</div>
			<p class="source">
				{t('editor.source', { zip: pattern.zip_name, files: fileCount })}
			</p>
		</div>
		<div class="actions">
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
		</div>
	</header>

	{#if hasDuplicates}
		<div class="warnings">
			<DuplicateFilesBanner matches={pattern.duplicate_matches} />
		</div>
	{/if}

	<div class="columns">
		<div class="details"><DetailsSection {editor} {categories} /></div>
		<div class="side">
			<CoverSection {editor} />
			<Banner tone="info">{t('editor.laterNote')}</Banner>
		</div>
		<div class="designs">
			<DesignsSection
				{editor}
				headingId={designHeadingId}
				onmovetodesign={startMoving}
				onmovetoother={(file: FileOut) => void moveFile(file, null)}
				ondeletefile={askToDeleteFile}
			/>
		</div>
		<div class="files">
			<FilesSection
				{editor}
				otherHeadingId={otherFilesHeadingId}
				onmovetodesign={startMoving}
				ondeletefile={askToDeleteFile}
			/>
		</div>
	</div>
</div>

{#if moving}
	{@const { file, currentDesignId } = moving}
	<MoveFileDialog
		fileName={file.name}
		{currentDesignId}
		designs={pattern.designs}
		designName={(design: DesignOut) => editor.designName(design.id)}
		onmove={moveTo}
		onclose={() => (moving = null)}
	/>
{/if}

<ConfirmPrompt
	bind:open={confirmingDiscard}
	tone="danger"
	title={t('editor.discardPrompt.title', { title: editor.title })}
	text={t('editor.discardPrompt.text', { designs: designCount, files: fileCount })}
	confirmLabel={t('editor.discardPrompt.confirm')}
	cancelLabel={t('common.cancel')}
	confirming={discarding}
	onconfirm={discard}
/>

<ConfirmPrompt
	bind:open={confirmingFileDelete}
	tone="danger"
	title={t('editor.deleteFilePrompt.title', { name: fileToDelete?.name ?? '' })}
	text={t('editor.deleteFilePrompt.text')}
	confirmLabel={t('editor.file.delete')}
	cancelLabel={t('common.cancel')}
	confirming={deletingFile}
	onconfirm={deleteFile}
/>

<style>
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

		.side {
			grid-row: 1 / span 3;
		}
	}

	@media (max-width: 639px) {
		.head-text {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip-path: inset(50%);
			white-space: nowrap;
		}

		.header {
			padding: 12px 16px;
		}

		.columns {
			gap: 16px;
			padding: 16px 16px 32px;
		}
	}
</style>
