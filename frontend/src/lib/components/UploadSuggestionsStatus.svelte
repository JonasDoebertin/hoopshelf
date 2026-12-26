<script lang="ts">
	import Minus from '@lucide/svelte/icons/minus';
	import Plus from '@lucide/svelte/icons/plus';
	import { t } from '#lib/i18n/index.svelte.js';
	import IconButton from './IconButton.svelte';
	import ProgressStep from './ProgressStep.svelte';
	import type { UploadStepRow } from './upload-steps.js';

	type Props = {
		/** Leave out to show that suggestions are on their way without the steps before. */
		steps?: UploadStepRow[];
		stepsShown?: boolean;
		toggleSize?: 44 | 36;
	};

	let { steps, stepsShown = $bindable(false), toggleSize = 36 }: Props = $props();

	const id = $props.id();
</script>

<div class="suggestions-status">
	<div class="line" class:alone={!steps}>
		<span class="dot" aria-hidden="true"><span class="pulse"></span></span>
		<span class="label">{t('upload.ready.gettingSuggestions')}</span>
		{#if steps}
			<IconButton
				icon={stepsShown ? Minus : Plus}
				label={stepsShown ? t('upload.progress.hideSteps') : t('upload.progress.showSteps')}
				variant="plain"
				tone="muted"
				size={toggleSize}
				aria-expanded={stepsShown}
				aria-controls="{id}-steps"
				onclick={() => (stepsShown = !stepsShown)}
			/>
		{/if}
	</div>
	{#if steps}
		<ol id="{id}-steps" hidden={!stepsShown}>
			{#if stepsShown}
				{#each steps as step, index (step.key)}
					<ProgressStep
						state={step.state}
						label={step.label}
						detail={step.detail}
						last={index === steps.length - 1}
					/>
				{/each}
			{/if}
		</ol>
	{/if}
</div>

<style>
	.suggestions-status {
		display: flex;
		flex-direction: column;
		gap: var(--suggestions-status-gap, 14px);
		text-align: start;
	}

	.line {
		display: flex;
		align-items: center;
		gap: 10px;
		padding-top: 8px;
		border-top: 1px solid var(--border);
	}

	.line.alone {
		padding-top: 14px;
	}

	.dot {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 16px;
		height: 16px;
		border: 2px solid var(--accent);
		border-radius: var(--radius-pill);
		background: var(--surface);
	}

	.pulse {
		width: 6px;
		height: 6px;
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

	.label {
		flex: 1;
		color: var(--text-muted);
		font: 400 var(--suggestions-status-font-size, 13px) / 1.4 var(--font-body);
	}

	ol {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	ol[hidden] {
		display: none;
	}
</style>
