<script lang="ts">
	import Plus from '@lucide/svelte/icons/plus';
	import type { components } from '#lib/api/schema.js';
	import Button from '#lib/components/Button.svelte';
	import { companionPositions } from '#lib/components/companion-files.js';
	import FileRow from '#lib/components/FileRow.svelte';
	import { isCompactList } from '#lib/components/instruction-files.js';
	import InstructionList from '#lib/components/InstructionList.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import type { ActionMenuItem } from '#lib/components/action-menu.js';
	import { takeChosenFiles } from '#lib/components/zip-picker.js';
	import AdditionRows from './AdditionRows.svelte';
	import EditorSection from './EditorSection.svelte';

	type FileOut = components['schemas']['FileOut'];

	type Props = {
		editor: Editor;
		phone: boolean;
		headingId: string;
		otherHeadingId: string;
		fileActions: (file: FileOut) => ActionMenuItem[];
		/** Offers the actions of a file in a sheet; without it they open as a menu. */
		onfileactions?: (file: FileOut) => void;
	};

	let { editor, phone, headingId, otherHeadingId, fileActions, onfileactions }: Props = $props();
	let picker = $state<HTMLInputElement>();
	const instructionsHeadingId = $props.id();
	const instructions = $derived(editor.pattern.instructions);
	const compact = $derived(isCompactList(instructions));
	const designs = $derived(editor.pattern.designs);
	const someAreWithDesigns = $derived(designs.some((design) => design.instructions.length > 0));
	const otherFiles = $derived(editor.pattern.other_files);
	const companions = $derived(companionPositions(otherFiles));
</script>

{#snippet addAction()}
	<Button type="secondary" size={phone ? 'md' : 'sm'} icon={Plus} onclick={() => picker?.click()}>
		{t('editor.files.add')}
	</Button>
	<input
		bind:this={picker}
		type="file"
		multiple
		hidden
		data-testid="add-files-input"
		onchange={(event) => editor.additions.add(takeChosenFiles(event.currentTarget), 'file')}
	/>
{/snippet}

<EditorSection title={t('editor.files.title')} {headingId} actions={addAction}>
	<AdditionRows additions={editor.additions} items={editor.additions.files} bordered />
	<div class="row" class:compact>
		<div class="instructions">
			{#if compact}
				<h3 class="label" id={instructionsHeadingId}>{t('editor.files.instructions')}</h3>
			{/if}
			{#if instructions.length > 0}
				<InstructionList
					{instructions}
					labelledby={compact ? instructionsHeadingId : headingId}
					actions={onfileactions ? undefined : fileActions}
					onactions={onfileactions}
				/>
			{:else}
				<p class="no-instructions">
					{someAreWithDesigns
						? t('editor.files.instructionsWithDesigns')
						: t('editor.files.noInstructions')}
				</p>
			{/if}
		</div>
		<div class="other">
			<h3 class="label" id={otherHeadingId} tabindex="-1">{t('editor.files.other')}</h3>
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
			<p class="hint">
				{otherFiles.length > 0 && designs.length > 0
					? t('editor.files.otherHint')
					: t('editor.files.otherHintEmpty')}
			</p>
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

	.row.compact {
		grid-template-columns: repeat(2, minmax(0, 1fr));
	}

	.instructions {
		display: flex;
		flex-direction: column;
		gap: 8px;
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

	.label {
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
		.row,
		.row.compact {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
