<script lang="ts">
	import { t } from '#lib/i18n/index.svelte.js';
	import type { ActionMenuItem } from './action-menu.js';
	import DocumentPreview from './DocumentPreview.svelte';
	import { documentMeta, isCompactList, type InstructionOut } from './instruction-files.js';
	import InstructionRows from './InstructionRows.svelte';

	type Props = {
		instructions: InstructionOut[];
		/** The id of the heading above the list. */
		labelledby?: string;
		actions?: (instruction: InstructionOut) => ActionMenuItem[];
		/** Offers the actions somewhere else, such as a bottom sheet on the phone. */
		onactions?: (instruction: InstructionOut) => void;
	};

	let { instructions, labelledby, actions, onactions }: Props = $props();

	function noteOn(instruction: InstructionOut): string {
		const meta = documentMeta(instruction);
		const manageable = actions !== undefined || onactions !== undefined;
		return manageable && instruction.is_added ? `${meta} · ${t('addedByYou')}` : meta;
	}
</script>

{#if isCompactList(instructions)}
	<InstructionRows
		rows={instructions.map((instruction) => ({
			instruction,
			name: instruction.name,
			note: noteOn(instruction)
		}))}
		{labelledby}
		{actions}
		{onactions}
	/>
{:else}
	<ul class="previews" aria-labelledby={labelledby}>
		{#each instructions as instruction (instruction.id)}
			<li>
				<DocumentPreview
					{instruction}
					actions={actions?.(instruction)}
					onactions={onactions && (() => onactions(instruction))}
				/>
			</li>
		{/each}
	</ul>
{/if}

<style>
	.previews {
		display: flex;
		flex-direction: column;
		gap: 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}
</style>
