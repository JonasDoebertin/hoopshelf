<script lang="ts">
	import type { components } from '#lib/api/schema.js';
	import { companionPositions } from '#lib/components/companion-files.js';
	import DocumentPreview from '#lib/components/DocumentPreview.svelte';
	import FileRow from '#lib/components/FileRow.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import type { ActionMenuItem } from '#lib/components/action-menu.js';
	import EditorSection from './EditorSection.svelte';

	type FileOut = components['schemas']['FileOut'];

	type Props = {
		editor: Editor;
		otherHeadingId: string;
		fileActions: (file: FileOut) => ActionMenuItem[];
		/** Offers the actions of a file in a sheet; without it they open as a menu. */
		onfileactions?: (file: FileOut) => void;
	};

	let { editor, otherHeadingId, fileActions, onfileactions }: Props = $props();
	const instructions = $derived(editor.pattern.instructions);
	const otherFiles = $derived(editor.pattern.other_files);
	const companions = $derived(companionPositions(otherFiles));
</script>

<EditorSection title={t('editor.files.title')}>
	<div class="row">
		<div class="instructions">
			{#each instructions as instruction (instruction.id)}
				<DocumentPreview {instruction} />
			{:else}
				<p class="no-instructions">{t('editor.files.noInstructions')}</p>
			{/each}
		</div>
		<div class="other">
			<h3 class="other-label" id={otherHeadingId} tabindex="-1">{t('editor.files.other')}</h3>
			{#if otherFiles.length > 0}
				<ul class="other-files" aria-labelledby={otherHeadingId}>
					{#each otherFiles as file (file.id)}
						<li>
							<FileRow
								{file}
								companion={companions.get(file.id)}
								actions={onfileactions ? undefined : fileActions(file)}
								onactions={onfileactions ? () => onfileactions(file) : undefined}
							/>
						</li>
					{/each}
				</ul>
			{/if}
			<p class="hint">{t('editor.files.otherHint')}</p>
		</div>
	</div>
</EditorSection>

<style>
	.row {
		display: grid;
		grid-template-columns: minmax(0, 280px) minmax(0, 1fr);
		gap: 20px;
		align-items: start;
	}

	.instructions {
		display: flex;
		flex-direction: column;
		gap: 12px;
		min-width: 0;
	}

	.no-instructions {
		display: flex;
		align-items: center;
		justify-content: center;
		min-height: 120px;
		margin: 0;
		padding: 16px;
		border: 1px dashed var(--border-strong);
		border-radius: 14px;
		background: var(--surface-sunken);
		color: var(--text-muted);
		font: 400 14px/1.4 var(--font-body);
		text-align: center;
	}

	.other {
		display: flex;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
	}

	.other-label {
		margin: 0;
		color: var(--text);
		font: 600 14px/1.4 var(--font-body);
	}

	.other-files {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.other-files :global(.file-row) {
		min-height: 48px;
		padding-left: 8px;
	}

	.hint {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	@media (max-width: 639px) {
		.row {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
