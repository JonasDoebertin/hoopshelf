<script lang="ts" module>
	export type FileChipState = 'default' | 'preferred' | 'flagged' | 'missing' | 'open';
</script>

<script lang="ts">
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import Plus from '@lucide/svelte/icons/plus';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
	import type { HTMLButtonAttributes } from 'svelte/elements';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = Omit<HTMLButtonAttributes, 'children'> & {
		format: string;
		state: FileChipState;
		/** The file behind the chip; a missing format has none. */
		fileName?: string;
		/** How often the format is in the design, when it is there more than once. */
		count?: number;
		/** Its menu is open: drawn as `open`, still named after its own state. */
		open?: boolean;
	};

	let { format, state, fileName = '', count = 1, open = false, ...rest }: Props = $props();

	const icons = { flagged: TriangleAlert, missing: Plus, open: ChevronDown } as const;
	const shownState = $derived(open ? 'open' : state);
	const Icon = $derived(shownState in icons ? icons[shownState as keyof typeof icons] : null);
	const text = $derived(count > 1 ? `${format} ×${count}` : format);
	const label = $derived.by(() => {
		if (state === 'missing') return t('fileChip.missing', { format });
		if (count > 1) return t('fileChip.doubled', { format, count });
		if (state === 'flagged') return t('fileChip.flagged', { format, file: fileName });
		if (state === 'preferred') return t('fileChip.preferred', { format, file: fileName });
		return t('fileChip.default', { format, file: fileName });
	});
</script>

{#snippet content()}
	{#if Icon}
		<Icon size={12} strokeWidth={2.5} aria-hidden="true" />
	{/if}
	{text}
{/snippet}

{#if state === 'missing'}
	<span class="file-chip missing" role="img" aria-label={label}>{@render content()}</span>
{:else}
	<button
		{...rest}
		type="button"
		class="file-chip touch-target {shownState}"
		aria-label={label}
		title={fileName || undefined}
	>
		{@render content()}
	</button>
{/if}

<style>
	.file-chip {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		gap: 5px;
		height: 32px;
		padding: 0 10px;
		border: 0;
		border-radius: var(--radius-pill);
		background: var(--surface-sunken);
		color: var(--text-muted);
		font: 600 12px/1 var(--font-mono);
		text-transform: uppercase;
		white-space: nowrap;
	}

	button.file-chip {
		cursor: pointer;
	}

	button.file-chip:hover {
		box-shadow: inset 0 0 0 1px var(--border-strong);
	}

	button.file-chip:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.preferred {
		background: var(--accent);
		color: var(--text-inverse);
	}

	.flagged {
		border: 1.5px solid var(--warning-border);
		background: var(--warning-soft);
		color: var(--warning);
	}

	.missing {
		border: 1.5px dashed var(--border-strong);
		background: transparent;
	}

	.open {
		border: 2px solid var(--accent);
		background: var(--surface);
		color: var(--accent-ink);
	}
</style>
