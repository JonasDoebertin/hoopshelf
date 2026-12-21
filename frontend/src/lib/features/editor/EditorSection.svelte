<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		title: string;
		summary?: string;
		children: Snippet;
	};

	let { title, summary, children }: Props = $props();

	const id = $props.id();
</script>

<section class="editor-section" aria-labelledby="{id}-title">
	<header class="head">
		<h2 class="title" id="{id}-title">{title}</h2>
		{#if summary}
			<span class="summary">{summary}</span>
		{/if}
	</header>
	{@render children()}
</section>

<style>
	.editor-section {
		display: flex;
		flex-direction: column;
		gap: 20px;
		min-width: 0;
		padding: 24px;
		border: 1px solid var(--border);
		border-radius: 20px;
		background: var(--surface);
	}

	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 4px 10px;
	}

	.title {
		margin: 0;
		color: var(--text);
		font: 700 20px/1.3 var(--font-heading);
	}

	.summary {
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}
</style>
