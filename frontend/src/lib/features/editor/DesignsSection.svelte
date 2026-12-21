<script lang="ts">
	import type { components } from '#lib/api/schema.js';
	import DesignItem from '#lib/components/DesignItem.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import EditorSection from './EditorSection.svelte';
	import { fileActions } from './file-actions.js';

	type DesignOut = components['schemas']['DesignOut'];
	type FileOut = components['schemas']['FileOut'];

	type Props = {
		editor: Editor;
		headingId: (designId: number) => string;
		onmovetodesign: (file: FileOut, currentDesignId: number | null) => void;
		onmovetoother: (file: FileOut) => void;
		ondeletefile: (file: FileOut) => void;
	};

	let { editor, headingId, onmovetodesign, onmovetoother, ondeletefile }: Props = $props();

	const designs = $derived(editor.pattern.designs);
	const fileCount = $derived(designs.reduce((count, design) => count + design.files.length, 0));
	const designsWithDuplicates = $derived(
		new Set(
			editor.pattern.duplicate_matches.flatMap((match) => match.files.map((file) => file.design_id))
		)
	);
	function actionsFor(design: DesignOut) {
		return (file: FileOut) =>
			fileActions(file, {
				canMoveToDesign: designs.length > 1,
				inDesign: true,
				onmovetodesign: () => onmovetodesign(file, design.id),
				onmovetoother: () => onmovetoother(file),
				ondelete: () => ondeletefile(file)
			});
	}

	const summary = $derived(
		t('editor.designs.summary', {
			designs: t('pattern.designs', { count: designs.length }),
			files: t('editor.fileCount', { count: fileCount })
		})
	);
</script>

<EditorSection title={t('editor.designs.title')} {summary}>
	{#if designs.length > 0}
		<div class="grid">
			{#each designs as design (design.id)}
				<DesignItem
					{design}
					headingId={headingId(design.id)}
					name={editor.designName(design.id)}
					flagged={designsWithDuplicates.has(design.id)}
					fileActions={actionsFor(design)}
					onrename={(name: string) => editor.renameDesign(design.id, name)}
					onrenamestart={() => editor.focusField(`design-name:${design.id}`)}
					onrenameend={() => void editor.blurField(`design-name:${design.id}`)}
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
