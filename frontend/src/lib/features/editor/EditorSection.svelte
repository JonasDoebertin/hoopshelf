<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		title: string;
		summary?: string;
		/** The phone shows the section without its heading, as the fields speak for themselves. */
		phoneHeading?: boolean;
		children: Snippet;
	};

	let { title, summary, phoneHeading = true, children }: Props = $props();

	const id = $props.id();
</script>

<section class="editor-section" aria-labelledby="{id}-title">
	<header class="head" class:phone-hidden={!phoneHeading}>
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

	@media (max-width: 639px) {
		.editor-section {
			gap: 16px;
			padding: 0;
			border: 0;
			background: transparent;
		}

		.title {
			font-size: 22px;
		}

		.phone-hidden {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip-path: inset(50%);
			white-space: nowrap;
		}
	}
</style>
