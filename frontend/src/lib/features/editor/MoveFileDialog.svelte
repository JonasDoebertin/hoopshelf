<script lang="ts">
	import { modal } from '#lib/a11y/modal.js';
	import DesignPicker from '#lib/components/DesignPicker.svelte';
	import type { DesignPickerProps, PickTarget } from '#lib/components/design-picker.js';

	type Props = Omit<DesignPickerProps, 'onchoose' | 'selected'> & {
		/** The control she opened the picker from; the picker opens next to it. */
		anchor: Element | null;
		onmove: (target: PickTarget) => void;
		onclose: () => void;
	};

	let { anchor, onmove, onclose, ...picker }: Props = $props();

	const GAP = 4;
	const MARGIN = 8;
	const MAX_HEIGHT = 420;

	let position = $state({ top: 0, left: 0, maxHeight: MAX_HEIGHT });
	let dialog = $state<HTMLDialogElement>();

	$effect(() => {
		if (!dialog) return;
		const width = dialog.offsetWidth;
		const box = anchor?.getBoundingClientRect() ?? {
			top: innerHeight / 3,
			bottom: innerHeight / 3,
			left: (innerWidth - width) / 2,
			right: (innerWidth + width) / 2
		};
		const below = innerHeight - box.bottom - GAP - MARGIN;
		const above = box.top - GAP - MARGIN;
		const opensBelow = below >= Math.min(MAX_HEIGHT, above);
		const maxHeight = Math.min(MAX_HEIGHT, opensBelow ? below : above);
		const left = Math.min(Math.max(box.right - width, MARGIN), innerWidth - width - MARGIN);
		position = {
			top: opensBelow ? box.bottom + GAP : box.top - GAP - Math.min(maxHeight, dialog.offsetHeight),
			left,
			maxHeight
		};
	});

	function choose(target: PickTarget) {
		onmove(target);
		onclose();
	}
</script>

<dialog
	bind:this={dialog}
	class="move-file-dialog"
	aria-label={picker.title}
	style:top="{position.top}px"
	style:left="{position.left}px"
	style:max-height="{position.maxHeight}px"
	{@attach modal(onclose)}
>
	<DesignPicker {...picker} onchoose={choose} />
</dialog>

<style>
	.move-file-dialog {
		position: fixed;
		inset: auto;
		width: 300px;
		max-width: calc(100vw - 16px);
		margin: 0;
		padding: 8px;
		border: 1px solid var(--border);
		border-radius: 14px;
		background: var(--surface);
		box-shadow: var(--shadow-lg);
		color: var(--text);
		overflow: hidden;
	}

	.move-file-dialog[open] {
		display: flex;
		flex-direction: column;
	}

	.move-file-dialog::backdrop {
		background: transparent;
	}
</style>
