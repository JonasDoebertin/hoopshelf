<script lang="ts" module>
	import type { InstructionOut } from './instruction-files.js';

	export type InstructionRow = { instruction: InstructionOut; name: string; note: string };
</script>

<script lang="ts">
	import FileText from '@lucide/svelte/icons/file-text';
	import type { ActionMenuItem } from './action-menu.js';
	import FileControl from './FileControl.svelte';

	type Props = {
		rows: InstructionRow[];
		/** The id of the heading above the list. */
		labelledby?: string;
		actions?: (instruction: InstructionOut) => ActionMenuItem[];
		/** Offers the actions somewhere else, such as a bottom sheet on the phone. */
		onactions?: (instruction: InstructionOut) => void;
	};

	let { rows, labelledby, actions, onactions }: Props = $props();
</script>

<ul class="instruction-rows" aria-labelledby={labelledby}>
	{#each rows as { instruction, name, note } (instruction.id)}
		<li class="row">
			<FileText class="icon" size={20} aria-hidden="true" />
			<span class="text">
				<span class="name" title={name}>{name}</span>
				<span class="note" title={note}>{note}</span>
			</span>
			<FileControl
				file={instruction}
				actions={actions?.(instruction)}
				onactions={onactions && (() => onactions(instruction))}
			/>
		</li>
	{/each}
</ul>

<style>
	.instruction-rows {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		border: 1px solid var(--border);
		border-radius: 14px;
		background: var(--surface);
		list-style: none;
	}

	.row {
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 56px;
		padding: 0 6px 0 14px;
	}

	.row + .row {
		border-top: 1px solid var(--border);
	}

	.row > :global(.icon) {
		flex-shrink: 0;
		color: var(--danger);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		min-width: 0;
	}

	.name,
	.note {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.name {
		color: var(--text);
		font: 600 14px/1.3 var(--font-body);
	}

	.note {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}
</style>
