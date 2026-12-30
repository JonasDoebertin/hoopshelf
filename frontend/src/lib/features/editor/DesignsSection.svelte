<script lang="ts">
	import type { components } from '#lib/api/schema.js';
	import type { ActionMenuItem } from '#lib/components/action-menu.js';
	import Button from '#lib/components/Button.svelte';
	import DesignItem from '#lib/components/DesignItem.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import EditorSection from './EditorSection.svelte';
	import LargeSetDesigns from './LargeSetDesigns.svelte';
	import NeedsLookBanner from './NeedsLookBanner.svelte';

	type DesignOut = components['schemas']['DesignOut'];
	type FileOut = components['schemas']['FileOut'];

	/** Above this many designs the review lists them compactly with filters (D-60). */
	const LARGE_SET = 12;

	type Props = {
		editor: Editor;
		phone: boolean;
		headingId: (designId: number) => string;
		/** The section heading, where focus goes when a design's own row is filtered out. */
		sectionHeadingId?: string;
		fileActions: (file: FileOut, design: DesignOut) => ActionMenuItem[];
		onfileactions?: (file: FileOut, design: DesignOut) => void;
		/** Marks designs whose files are already in another pattern, while she decides about an upload. */
		showDuplicates?: boolean;
		/** Offers to split the pattern; the phone offers it among its other actions. */
		onsplit?: () => void;
	};

	let {
		editor,
		phone,
		headingId,
		sectionHeadingId,
		fileActions,
		onfileactions,
		showDuplicates = true,
		onsplit
	}: Props = $props();

	const designs = $derived(editor.pattern.designs);
	const fileCount = $derived(
		designs.reduce(
			(count, { files, instructions }) => count + files.length + instructions.length,
			0
		)
	);
	const largeSet = $derived(designs.length > LARGE_SET);
	const duplicateOf = $derived(
		new Map(
			(showDuplicates ? editor.pattern.duplicate_matches : []).flatMap((match) =>
				match.files.flatMap((file) =>
					file.design_id === null ? [] : [[file.design_id, match.pattern.title] as const]
				)
			)
		)
	);
	const nameOf = (design: DesignOut) => editor.designName(design.id);

	const summary = $derived(
		t('editor.designs.summary', {
			designs: t('pattern.designs', { count: designs.length }),
			files: t('editor.fileCount', { count: fileCount })
		})
	);
	const title = $derived(
		phone && duplicateOf.size > 0 ? t('editor.designs.titleInUpload') : t('editor.designs.title')
	);
</script>

{#snippet splitAction()}
	<Button type="secondary" size="sm" onclick={onsplit}>{t('split.open')}</Button>
{/snippet}

<EditorSection
	{title}
	{summary}
	headingId={sectionHeadingId}
	actions={onsplit ? splitAction : undefined}
>
	{#if !largeSet && editor.pattern.needs_look_count > 0}
		<NeedsLookBanner {designs} needsLookCount={editor.pattern.needs_look_count} {nameOf} />
	{/if}
	{#if phone || largeSet}
		<LargeSetDesigns
			{editor}
			layout={phone ? 'collapsible' : 'chips'}
			withFilters={largeSet}
			{headingId}
			{duplicateOf}
			{fileActions}
			{onfileactions}
		/>
	{:else if designs.length > 0}
		<div class="grid">
			{#each designs as design (design.id)}
				<DesignItem
					{design}
					headingId={headingId(design.id)}
					name={nameOf(design)}
					flagged={design.needs_look || duplicateOf.has(design.id)}
					fileActions={(file: FileOut) => fileActions(file, design)}
					onrename={(name: string) => editor.renameDesign(design.id, name)}
					onrenamestart={() => editor.focusField(`design-name:${design.id}`)}
					onrenameend={() => void editor.blurField(`design-name:${design.id}`)}
					comment={editor.designComment(design.id)}
					oncomment={(comment: string) => editor.setDesignComment(design.id, comment)}
					oncommentstart={() => editor.focusField(`design-comment:${design.id}`)}
					oncommentend={() => void editor.blurField(`design-comment:${design.id}`)}
				/>
			{/each}
		</div>
	{/if}
</EditorSection>

<style>
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
		gap: 16px;
	}
</style>
