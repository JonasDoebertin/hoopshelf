<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		title: string;
		text?: string;
		/** 1 where the empty state is all the page shows, so its title names the page. */
		level?: 1 | 2;
		children?: Snippet;
	};

	let { title, text, level = 2, children }: Props = $props();
</script>

<section class="empty-state">
	<svg class="hoop" width="56" height="56" viewBox="0 0 56 56" aria-hidden="true">
		<circle class="ring" cx="28" cy="28" r="26" />
		<circle class="fabric" cx="28" cy="28" r="24" />
		<circle class="stitch" cx="28" cy="28" r="14" />
	</svg>
	<svelte:element this={`h${level}`} class="title">{title}</svelte:element>
	{#if text}
		<p class="text">{text}</p>
	{/if}
	{#if children}
		<div class="action">{@render children()}</div>
	{/if}
</section>

<style>
	.empty-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 12px;
		width: 100%;
		max-width: var(--empty-state-width, 520px);
		padding: var(--empty-state-padding, 32px);
		text-align: center;
	}

	.ring {
		fill: none;
		stroke: var(--accent);
		stroke-width: 4;
	}

	.fabric {
		fill: var(--surface);
	}

	.stitch {
		fill: none;
		stroke: var(--secondary-strong);
		stroke-width: 2;
		stroke-linecap: round;
		stroke-dasharray: 4 3;
	}

	.title {
		margin: 0;
		color: var(--text);
		font: 700 24px/1.25 var(--font-heading);
	}

	.text {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.5 var(--font-body);
	}

	.action {
		display: flex;
		align-self: stretch;
		justify-content: center;
	}
</style>
