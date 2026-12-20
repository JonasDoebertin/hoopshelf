<script lang="ts">
	import Dropzone from '#lib/components/Dropzone.svelte';

	type Props = {
		onfiles: (files: File[]) => void;
	};

	let { onfiles }: Props = $props();

	let dragDepth = 0;
	let dragging = $state(false);

	function carriesFiles(event: DragEvent): boolean {
		return event.dataTransfer?.types.includes('Files') ?? false;
	}

	function stopDragging() {
		dragDepth = 0;
		dragging = false;
	}

	function enter(event: DragEvent) {
		if (!carriesFiles(event)) return;
		event.preventDefault();
		dragDepth += 1;
		dragging = true;
	}

	function over(event: DragEvent) {
		if (!carriesFiles(event)) return;
		event.preventDefault();
		if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
	}

	function leave(event: DragEvent) {
		if (!carriesFiles(event)) return;
		dragDepth = Math.max(0, dragDepth - 1);
		if (dragDepth === 0) dragging = false;
	}

	function drop(event: DragEvent) {
		if (!carriesFiles(event)) return;
		stopDragging();
		if (event.defaultPrevented) return;
		event.preventDefault();
		onfiles([...(event.dataTransfer?.files ?? [])]);
	}
</script>

<svelte:window
	ondragenter={enter}
	ondragover={over}
	ondragleave={leave}
	ondrop={drop}
	ondragend={stopDragging}
/>

{#if dragging}
	<div class="overlay" data-testid="window-drop-target">
		<Dropzone variant="window" />
	</div>
{/if}

<style>
	.overlay {
		position: fixed;
		inset: 0;
		z-index: 60;
		padding: 40px;
		background: color-mix(in srgb, var(--bg) 90%, transparent);
		pointer-events: none;
	}
</style>
