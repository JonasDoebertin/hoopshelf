<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		children: Snippet;
	};

	let { children }: Props = $props();
</script>

<div class="sticky-action-bar">
	{@render children()}
</div>

<style>
	.sticky-action-bar {
		position: sticky;
		bottom: 0;
		z-index: 10;
		display: flex;
		gap: 10px;
		padding: 12px 16px calc(12px + env(safe-area-inset-bottom));
		border-top: 1px solid var(--border);
		background: var(--surface);
	}

	.sticky-action-bar > :global(*) {
		flex: 1 1 0;
	}
</style>
