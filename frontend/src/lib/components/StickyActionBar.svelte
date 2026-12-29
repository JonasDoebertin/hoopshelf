<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		children: Snippet;
		/** Keeps the first button at its own width, as a Cancel next to the main action. */
		narrowFirst?: boolean;
		/** Says why the main action is disabled; null while it is not. */
		hint?: string | null;
	};

	let { children, narrowFirst = false, hint }: Props = $props();
</script>

<div class="sticky-action-bar">
	{#if hint !== undefined}
		<div role="status">
			{#if hint}<p class="hint">{hint}</p>{/if}
		</div>
	{/if}
	<div class="buttons" class:narrow-first={narrowFirst}>
		{@render children()}
	</div>
</div>

<style>
	.sticky-action-bar {
		position: sticky;
		bottom: 0;
		z-index: 10;
		padding: 12px 16px calc(12px + env(safe-area-inset-bottom));
		border-top: 1px solid var(--border);
		background: var(--surface);
	}

	.hint {
		margin: 0 0 10px;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.buttons {
		display: flex;
		gap: 10px;
	}

	.buttons > :global(*) {
		flex: 1 1 0;
	}

	.narrow-first > :global(:first-child) {
		flex: none;
	}
</style>
