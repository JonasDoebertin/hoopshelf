<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import { t } from '#lib/i18n/index.svelte.js';
	import Button from './Button.svelte';

	type Props = {
		value: string;
		state: 'pending' | 'accepted';
		/** A change of this suggestion is being stored. */
		busy?: boolean;
		onaccept: () => void;
		ondismiss: () => void;
		onundo: () => void;
		/** The control she uses next on this suggestion: Accept while pending, Undo once accepted. */
		action?: HTMLElement;
	};

	let {
		value,
		state: suggestionState,
		busy = false,
		onaccept,
		ondismiss,
		onundo,
		action = $bindable()
	}: Props = $props();

	const id = $props.id();
</script>

{#if suggestionState === 'pending'}
	<div class="suggestion-field" role="group" aria-labelledby="{id}-text">
		<p class="text" id="{id}-text">
			<span class="caption">{t('suggestion.suggested')}</span>
			<span class="value">{value}</span>
		</p>
		<div class="actions">
			<Button type="secondary" size="sm" disabled={busy} onclick={ondismiss}>
				{t('suggestion.dismiss')}
			</Button>
			<Button type="primary" size="sm" disabled={busy} bind:element={action} onclick={onaccept}>
				{t('suggestion.accept')}
			</Button>
		</div>
	</div>
{:else}
	<p class="accepted">
		<Check class="icon" size={14} aria-hidden="true" />
		<span id="{id}-accepted">{t('suggestion.accepted')} ·</span>
		<button
			bind:this={action}
			type="button"
			class="undo touch-target"
			aria-describedby="{id}-accepted"
			disabled={busy}
			onclick={onundo}
		>
			{t('suggestion.undo')}
		</button>
	</p>
{/if}

<style>
	.suggestion-field {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px;
		padding: 8px 8px 8px 12px;
		border-radius: 10px;
		background: var(--info-soft);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 1px;
		min-width: 0;
		margin: 0;
	}

	.caption {
		color: var(--info);
		font: 600 12px/1.3 var(--font-body);
	}

	.value {
		min-width: 0;
		overflow-wrap: anywhere;
		color: var(--text);
		font: 600 15px/1.35 var(--font-body);
	}

	.actions {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		gap: 8px;
		margin-left: auto;
	}

	.accepted {
		display: flex;
		align-items: center;
		gap: 6px;
		margin: 0;
		color: var(--success);
		font: 400 13px/1.3 var(--font-body);
	}

	.accepted :global(.icon) {
		flex-shrink: 0;
	}

	.undo {
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--accent-ink);
		font: 700 13px/1.3 var(--font-body);
		cursor: pointer;
	}

	.undo:hover:not(:disabled) {
		text-decoration: underline;
	}

	.undo:disabled {
		cursor: default;
		opacity: 0.6;
	}

	.undo:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 2px;
	}
</style>
