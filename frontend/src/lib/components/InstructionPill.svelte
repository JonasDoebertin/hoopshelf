<script lang="ts">
	import FileText from '@lucide/svelte/icons/file-text';

	type Props = {
		/** "PDF" or "DOCX" */
		type: string;
	};

	let { type }: Props = $props();
</script>

<span class="instruction-pill">
	<FileText class="icon" size={14} aria-hidden="true" />
	{type}
</span>

<style>
	.instruction-pill {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		gap: 4px;
		height: 22px;
		padding: 0 6px;
		border: 1px solid var(--border-strong);
		border-radius: 6px;
		background: var(--surface);
		color: var(--text);
		font: 600 12px/1.25 var(--font-mono);
	}

	.instruction-pill :global(.icon) {
		flex-shrink: 0;
		color: var(--danger);
	}
</style>
