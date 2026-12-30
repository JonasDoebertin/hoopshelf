<script lang="ts">
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Download from '@lucide/svelte/icons/download';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { resolve } from '$app/paths';
	import type { PatternDetail } from '#lib/api/patterns.js';
	import ActionMenu from '#lib/components/ActionMenu.svelte';
	import Badge from '#lib/components/Badge.svelte';
	import Button from '#lib/components/Button.svelte';
	import { companionPositions } from '#lib/components/companion-files.js';
	import FileRow from '#lib/components/FileRow.svelte';
	import { isCompactList } from '#lib/components/instruction-files.js';
	import InstructionList from '#lib/components/InstructionList.svelte';
	import { DEFAULT_LIBRARY_QUERY, libraryHref } from '#lib/features/library/libraryQuery.js';
	import { formatBytes, formatDate, formatList } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { backToLibrary } from './back-to-library.svelte.js';
	import { deletePatternAndLeave } from './delete-pattern.js';
	import DeletePatternPrompt from '#lib/features/DeletePatternPrompt.svelte';
	import DesignsPanel from './DesignsPanel.svelte';
	import DownloadActions from './DownloadActions.svelte';
	import Gallery from './Gallery.svelte';

	type Props = {
		pattern: PatternDetail;
		/** What she typed to filter the designs of a large set. */
		designQuery?: string;
	};

	let { pattern, designQuery = $bindable('') }: Props = $props();

	let confirmingDelete = $state(false);

	const goBack = backToLibrary();
	const headingIds = $props.id();
	const editHref = $derived(resolve('/patterns/[id]/edit', { id: String(pattern.id) }));
	const categoryHref = $derived(
		pattern.category &&
			libraryHref(resolve('/'), { ...DEFAULT_LIBRARY_QUERY, category: pattern.category.id })
	);
	const meta = $derived.by(() => {
		const designs = t('pattern.designs', { count: pattern.design_count });
		const added = t('detail.added', { date: formatDate(pattern.created_at) });
		if (pattern.hoop_sizes.length === 0) return t('detail.meta', { designs, added });
		const hoops = formatList(pattern.hoop_sizes);
		return t('detail.metaWithHoops', { designs, hoops, added });
	});
	const companions = $derived(companionPositions(pattern.other_files));
	const hasNotes = $derived(pattern.notes.trim() !== '');
	const hasInstructions = $derived(pattern.instructions.length > 0);
	const compactDocs = $derived(isCompactList(pattern.instructions));
</script>

<article class="pattern-detail" aria-labelledby="{headingIds}-title">
	<nav class="breadcrumb" aria-label={t('detail.breadcrumb')}>
		<a class="crumb touch-target" href={resolve('/')} onclick={goBack}>
			<ArrowLeft size={16} aria-hidden="true" />
			{t('nav.library')}
		</a>
		{#if pattern.category && categoryHref}
			<span class="separator" aria-hidden="true">/</span>
			<!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- libraryHref adds a query to a resolved path -->
			<a class="crumb touch-target" href={categoryHref}>{pattern.category.name}</a>
		{/if}
	</nav>

	<div class="hero">
		<div class="gallery">
			<Gallery images={pattern.images} designs={pattern.designs} title={pattern.title} />
		</div>

		<div class="info">
			{#if pattern.category}
				<span class="category"><Badge>{pattern.category.name}</Badge></span>
			{/if}
			<h1 class="title" id="{headingIds}-title">{pattern.title}</h1>
			<p class="meta">{meta}</p>
			{#if pattern.tags.length > 0}
				<ul class="tags" aria-label={t('editor.details.tags')}>
					{#each pattern.tags as tag (tag)}
						<li><Badge>{tag}</Badge></li>
					{/each}
				</ul>
			{/if}

			{#if pattern.downloads.length > 0}
				<DownloadActions
					patternId={pattern.id}
					title={pattern.title}
					preferredFormat={pattern.preferred_format}
					downloads={pattern.downloads}
				/>
			{/if}

			<div class="actions">
				<Button type="secondary" size="sm" href={editHref}>{t('detail.edit')}</Button>
				{#if pattern.zips.length === 1}
					<Button type="secondary" size="sm" href={pattern.zips[0].download_url} download>
						{t('detail.originalZip')}
					</Button>
				{:else if pattern.zips.length > 1}
					<ActionMenu
						label={t('detail.originalZips')}
						align="start"
						width={340}
						items={pattern.zips.map((zip) => ({
							label: zip.name,
							detail: formatBytes(zip.size_bytes),
							icon: Download,
							href: zip.download_url
						}))}
					>
						{#snippet trigger({ props })}
							<button {...props} type="button" class="original-zips touch-target">
								{t('detail.originalZips')}
							</button>
						{/snippet}
					</ActionMenu>
				{/if}
				<span class="delete">
					<Button type="ghost" size="sm" icon={Trash2} onclick={() => (confirmingDelete = true)}>
						{t('detail.delete')}
					</Button>
				</span>
			</div>

			{#if hasNotes || hasInstructions}
				<div
					class="notes-and-docs"
					class:side-by-side={hasNotes && hasInstructions}
					class:compact-docs={compactDocs}
				>
					{#if hasNotes}
						<section class="notes" aria-labelledby="{headingIds}-notes">
							<h2 class="notes-label" id="{headingIds}-notes">{t('detail.notes')}</h2>
							<p class="notes-text">{pattern.notes}</p>
						</section>
					{/if}
					{#if hasInstructions}
						<div class="docs">
							<InstructionList instructions={pattern.instructions} />
						</div>
					{/if}
				</div>
			{/if}
		</div>
	</div>

	{#if pattern.designs.length > 0}
		<DesignsPanel designs={pattern.designs} bind:query={designQuery} />
	{/if}

	{#if pattern.other_files.length > 0}
		<section class="other-files" aria-labelledby="{headingIds}-other">
			<h2 class="section-title" id="{headingIds}-other">{t('editor.files.other')}</h2>
			<ul class="file-list">
				{#each pattern.other_files as file (file.id)}
					<li><FileRow {file} companion={companions.get(file.id)} /></li>
				{/each}
			</ul>
		</section>
	{/if}
</article>

<DeletePatternPrompt
	bind:open={confirmingDelete}
	title={pattern.title}
	designCount={pattern.design_count}
	fileCount={pattern.file_count}
	zips={pattern.zips}
	ondelete={() => deletePatternAndLeave(pattern.id)}
/>

<style>
	.pattern-detail {
		display: flex;
		flex-direction: column;
		gap: 32px;
		padding: 20px 32px 48px;
	}

	.breadcrumb {
		display: flex;
		align-items: center;
		gap: 6px;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.crumb {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		color: inherit;
		text-decoration: none;
	}

	.crumb:hover {
		color: var(--text);
		text-decoration: underline;
	}

	.crumb:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 2px;
	}

	.hero {
		display: flex;
		flex-direction: column;
		gap: 24px;
	}

	.gallery,
	.info {
		min-width: 0;
	}

	.info {
		display: flex;
		flex-direction: column;
		align-items: stretch;
		gap: 20px;
	}

	.category {
		display: flex;
	}

	.title {
		margin: 0;
		overflow-wrap: anywhere;
		color: var(--text);
		font: 700 36px/1.3 var(--font-heading);
		letter-spacing: -0.5px;
	}

	.meta {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.35 var(--font-body);
	}

	.tags {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px;
	}

	.original-zips {
		height: 36px;
		padding: 0 14px;
		border: 1px solid var(--border-strong);
		border-radius: 10px;
		background: var(--surface);
		color: var(--text);
		font: 600 14px/1.2 var(--font-body);
		white-space: nowrap;
		cursor: pointer;
	}

	.original-zips:hover,
	.original-zips[aria-expanded='true'] {
		background: var(--surface-sunken);
	}

	.original-zips:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.delete :global(.button) {
		color: var(--danger);
	}

	.delete :global(.button:hover:not(:disabled)) {
		background: var(--danger-soft);
	}

	.notes-and-docs {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		align-items: start;
		gap: 16px;
	}

	.notes-and-docs.side-by-side {
		grid-template-columns: minmax(0, 1fr) 250px;
	}

	.notes-and-docs.side-by-side.compact-docs {
		grid-template-columns: repeat(2, minmax(0, 1fr));
	}

	.notes {
		display: flex;
		flex-direction: column;
		gap: 8px;
		padding: 18px;
		border-radius: var(--radius-lg);
		background: var(--secondary);
	}

	.notes-label {
		margin: 0;
		color: var(--secondary-ink);
		font: 700 13px/1.3 var(--font-body);
	}

	.notes-text {
		margin: 0;
		overflow-wrap: anywhere;
		color: var(--text);
		font: 400 15px/1.5 var(--font-body);
		white-space: pre-line;
	}

	.docs {
		--document-page-height: 150px;

		max-width: 250px;
	}

	.compact-docs .docs {
		max-width: 412px;
	}

	.section-title {
		margin: 0 0 12px;
		color: var(--text);
		font: 700 28px/1.3 var(--font-heading);
	}

	.file-list {
		display: flex;
		flex-direction: column;
		max-width: 640px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	@media (min-width: 1200px) {
		.pattern-detail {
			gap: 40px;
			padding: 24px 64px 64px;
		}

		.hero {
			display: grid;
			grid-template-columns: minmax(0, 640fr) minmax(0, 624fr);
			align-items: start;
			gap: 48px;
		}

		.title {
			font-size: 44px;
			line-height: 1.25;
		}
	}
</style>
