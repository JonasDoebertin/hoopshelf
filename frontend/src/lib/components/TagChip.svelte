<script lang="ts">
	import X from '@lucide/svelte/icons/x';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		label: string;
		onremove?: () => void;
	};

	let { label, onremove }: Props = $props();
</script>

<span class="tag-chip" class:removable={onremove !== undefined}>
	{label}
	{#if onremove}
		<button
			type="button"
			class="remove touch-target"
			aria-label={t('tagChip.remove', { tag: label })}
			onclick={onremove}
		>
			<X size={16} aria-hidden="true" />
		</button>
	{/if}
</span>

<style>
	.tag-chip {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		gap: 4px;
		padding: 5px 12px;
		border: 1px solid var(--border-strong);
		border-radius: var(--radius-pill);
		background: var(--surface);
		color: var(--text);
		font: 400 14px/1.3 var(--font-body);
		white-space: nowrap;
	}

	.removable {
		padding-right: 6px;
	}

	.remove {
		display: inline-flex;
		padding: 0;
		border: 0;
		border-radius: var(--radius-pill);
		background: transparent;
		color: var(--text-muted);
		cursor: pointer;
	}

	.remove:hover {
		color: var(--text);
	}

	.remove:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 1px;
	}
</style>
