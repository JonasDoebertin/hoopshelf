<script lang="ts">
	import type { components } from '#lib/api/schema.js';
	import DocumentPreview from '#lib/components/DocumentPreview.svelte';

	type Props = {
		instructions: components['schemas']['InstructionOut'][];
	};

	let { instructions }: Props = $props();
</script>

<ul class="instructions-panel">
	{#each instructions as instruction (instruction.id)}
		<li><DocumentPreview {instruction} /></li>
	{/each}
</ul>

<style>
	.instructions-panel {
		--document-page-height: 150px;

		display: flex;
		flex-direction: column;
		gap: 16px;
		margin: 0;
		padding: 0;
		list-style: none;
	}
</style>
