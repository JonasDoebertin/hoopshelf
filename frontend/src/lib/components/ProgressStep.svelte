<script lang="ts" module>
	export type ProgressStepState = 'done' | 'active' | 'pending' | 'skipped' | 'failed';
</script>

<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import X from '@lucide/svelte/icons/x';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		state: ProgressStepState;
		label: string;
		detail?: string | null;
		last?: boolean;
	};

	let { state, label, detail = null, last = false }: Props = $props();

	const stateText = $derived(state === 'pending' ? null : t(`upload.stepState.${state}`));
</script>

<li class="step {state}" data-state={state} aria-current={state === 'active' ? 'step' : undefined}>
	<span class="rail" aria-hidden="true">
		<span class="dot">
			{#if state === 'done'}
				<Check size={14} strokeWidth={3} />
			{:else if state === 'failed'}
				<X size={14} strokeWidth={3} />
			{:else if state === 'active'}
				<span class="pulse"></span>
			{/if}
		</span>
		{#if !last}
			<span class="seam"></span>
		{/if}
	</span>
	<span class="text">
		<span class="label">
			{label}
			{#if stateText && stateText !== detail}
				<span class="visually-hidden">({stateText})</span>
			{/if}
		</span>
		{#if detail}
			<span class="detail">{detail}</span>
		{/if}
	</span>
</li>

<style>
	.step {
		display: flex;
		gap: 12px;
	}

	.rail {
		display: flex;
		flex-direction: column;
		flex-shrink: 0;
		align-items: center;
		width: 24px;
	}

	.dot {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 24px;
		height: 24px;
		border: 1.5px solid var(--border-strong);
		border-radius: var(--radius-pill);
		background: var(--surface);
		color: var(--text-inverse);
	}

	.seam {
		flex: 1;
		width: 2px;
		background: var(--border-strong);
	}

	.done .dot {
		border: 1px solid var(--accent);
		background: var(--accent);
	}

	.done .seam {
		background: var(--accent);
	}

	.active .dot {
		border: 2.5px solid var(--accent);
	}

	.failed .dot {
		border: 1px solid var(--danger);
		background: var(--danger);
	}

	.pulse {
		width: 10px;
		height: 10px;
		border-radius: var(--radius-pill);
		background: var(--accent);
	}

	@media (prefers-reduced-motion: no-preference) {
		.pulse {
			animation: pulse 1200ms ease-in-out infinite alternate;
		}
	}

	@keyframes pulse {
		from {
			opacity: 1;
		}

		to {
			opacity: 0.35;
		}
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
		padding: 2px 0 16px;
	}

	.label {
		color: var(--text);
		font: 600 15px/1.3 var(--font-body);
	}

	.pending .label,
	.skipped .label {
		color: var(--text-muted);
		font-weight: 400;
	}

	.detail {
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}
</style>
