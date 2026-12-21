<script lang="ts">
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { goto, invalidate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { LIBRARY_SUMMARY_DEPENDENCY, PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
	import { originalZipHref } from '#lib/api/downloads.js';
	import { ApiFailure, deletePattern } from '#lib/api/editing.js';
	import { errorMessage } from '#lib/api/errors.js';
	import type { PatternDetail } from '#lib/api/patterns.js';
	import Badge from '#lib/components/Badge.svelte';
	import Button from '#lib/components/Button.svelte';
	import FileRow from '#lib/components/FileRow.svelte';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import { DEFAULT_LIBRARY_QUERY, libraryHref } from '#lib/features/library/libraryQuery.js';
	import { formatDate } from '#lib/format/format.js';
	import { intlLocale, t } from '#lib/i18n/index.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import { upload } from '#lib/stores/upload.svelte.js';
	import { backToLibrary } from './back-to-library.svelte.js';
	import DeletePatternPrompt from '#lib/features/DeletePatternPrompt.svelte';
	import DesignsPanel from './DesignsPanel.svelte';
	import DownloadActions from './DownloadActions.svelte';
	import Gallery from './Gallery.svelte';
	import InstructionsPanel from './InstructionsPanel.svelte';

	type Props = {
		pattern: PatternDetail;
	};

	let { pattern }: Props = $props();

	const NOT_FOUND = 404;

	let confirmingDelete = $state(false);

	const goBack = backToLibrary();
	const headingIds = $props.id();
	// The edit route arrives with Task 8.3; until then the link is built on the resolved detail path.
	const editHref = $derived(`${resolve('/patterns/[id]', { id: String(pattern.id) })}/edit`);
	const categoryHref = $derived(
		pattern.category &&
			libraryHref(resolve('/'), { ...DEFAULT_LIBRARY_QUERY, category: pattern.category.id })
	);
	const meta = $derived.by(() => {
		const designs = t('pattern.designs', { count: pattern.design_count });
		const added = t('detail.added', { date: formatDate(pattern.created_at) });
		if (pattern.hoop_sizes.length === 0) return t('detail.meta', { designs, added });
		const hoops = new Intl.ListFormat(intlLocale(), { type: 'conjunction' }).format(
			pattern.hoop_sizes
		);
		return t('detail.metaWithHoops', { designs, hoops, added });
	});
	const hasNotes = $derived(pattern.notes.trim() !== '');
	const hasInstructions = $derived(pattern.instructions.length > 0);

	async function removePattern(): Promise<boolean> {
		try {
			await deletePattern(pattern.id);
		} catch (error) {
			const alreadyGone = error instanceof ApiFailure && error.status === NOT_FOUND;
			if (!alreadyGone) {
				const text = error instanceof ApiFailure ? errorMessage(error.body) : t('error.unknown');
				toasts.show(text, { tone: 'danger' });
				return false;
			}
		}
		upload.forgetPattern(pattern.id);
		await Promise.all([
			invalidate(LIBRARY_SUMMARY_DEPENDENCY),
			invalidate(PATTERN_LIST_DEPENDENCY)
		]).catch(() => undefined);
		await goto(resolve('/'));
		return true;
	}
</script>

<PhonePageHeader title={pattern.title} backHref={resolve('/')} onback={goBack} />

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
			<Gallery images={pattern.images} designs={pattern.designs} />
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
				<Button type="secondary" size="sm" href={originalZipHref(pattern.id)} download>
					{t('detail.originalZip')}
				</Button>
				<span class="delete">
					<Button type="ghost" size="sm" icon={Trash2} onclick={() => (confirmingDelete = true)}>
						{t('detail.delete')}
					</Button>
				</span>
			</div>

			{#if hasNotes || hasInstructions}
				<div class="notes-and-docs" class:side-by-side={hasNotes && hasInstructions}>
					{#if hasNotes}
						<section class="notes" aria-labelledby="{headingIds}-notes">
							<h2 class="notes-label" id="{headingIds}-notes">{t('detail.notes')}</h2>
							<p class="notes-text">{pattern.notes}</p>
						</section>
					{/if}
					{#if hasInstructions}
						<div class="docs">
							<InstructionsPanel instructions={pattern.instructions} />
						</div>
					{/if}
				</div>
			{/if}
		</div>
	</div>

	{#if pattern.designs.length > 0}
		<DesignsPanel designs={pattern.designs} />
	{/if}

	{#if pattern.other_files.length > 0}
		<section class="other-files" aria-labelledby="{headingIds}-other">
			<h2 class="section-title" id="{headingIds}-other">{t('editor.files.other')}</h2>
			<ul class="file-list">
				{#each pattern.other_files as file (file.id)}
					<li><FileRow {file} /></li>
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
	ondelete={removePattern}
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
		max-width: 250px;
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

	@media (max-width: 639px) {
		.pattern-detail {
			gap: 24px;
			padding: 16px 16px 32px;
		}

		.breadcrumb {
			display: none;
		}

		.title {
			font-size: 26px;
		}

		.notes-and-docs.side-by-side {
			grid-template-columns: minmax(0, 1fr);
		}

		.docs {
			max-width: none;
		}
	}
</style>
