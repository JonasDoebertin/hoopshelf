<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		title: string;
		summary?: string;
		/** The phone shows the section without its heading, as the fields speak for themselves. */
		phoneHeading?: boolean;
		/** Buttons at the end of the heading; they stay on the phone. */
		actions?: Snippet;
		/** Names the heading, for the page to move focus to. */
		headingId?: string;
		children: Snippet;
	};

	let { title, summary, phoneHeading = true, actions, headingId, children }: Props = $props();

	const id = $props.id();
	const titleId = $derived(headingId ?? `${id}-title`);
</script>

<section class="editor-section" aria-labelledby={titleId}>
	<header class="head" class:phone-hidden={!phoneHeading && !actions}>
		<h2 class="title" class:phone-hidden={!phoneHeading} id={titleId} tabindex="-1">
			{title}
		</h2>
		{#if summary}
			<span class="summary">{summary}</span>
		{/if}
		{#if actions}
			<div class="actions">{@render actions()}</div>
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

	.actions {
		display: flex;
		align-items: center;
		gap: 8px;
		margin-left: auto;
		align-self: center;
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

		.actions {
			flex-basis: 100%;
			margin: 8px 0 0;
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
