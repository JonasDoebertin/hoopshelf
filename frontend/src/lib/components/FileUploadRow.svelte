<script lang="ts">
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
	import X from '@lucide/svelte/icons/x';
	import { t } from '#lib/i18n/index.svelte.js';
	import IconButton from './IconButton.svelte';

	type Props = {
		fileName: string;
		/** The part that has been sent, from 0 to 1. */
		fraction: number;
		/** Why the file could not be added; without it the file is on its way. */
		error: string | null;
		ondismiss: () => void;
	};

	let { fileName, fraction, error, ondismiss }: Props = $props();

	const percent = $derived(Math.round(fraction * 100));
</script>

<div class={['file-upload-row', { failed: error !== null }]}>
	<span class="marker" aria-hidden="true">
		{#if error === null}
			<span class="pulse"></span>
		{:else}
			<TriangleAlert size={14} />
		{/if}
	</span>
	<span class="text">
		<span class="name" title={fileName}>{fileName}</span>
		<span class="detail">{error ?? t('fileUpload.uploading')}</span>
		{#if error === null}
			<span
				class="bar"
				role="progressbar"
				aria-label={t('fileUpload.label', { file: fileName })}
				aria-valuemin={0}
				aria-valuemax={100}
				aria-valuenow={percent}
			>
				<span class="fill" style:width="{percent}%"></span>
			</span>
		{/if}
	</span>
	{#if error !== null}
		<IconButton
			icon={X}
			label={t('fileUpload.dismiss', { file: fileName })}
			variant="plain"
			onclick={ondismiss}
		/>
	{/if}
</div>

<style>
	.file-upload-row {
		display: flex;
		gap: 12px;
		padding: 8px 12px 8px 8px;
	}

	.failed {
		padding-right: 0;
	}

	.marker {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 24px;
		height: 24px;
		border: 2.5px solid var(--accent);
		border-radius: var(--radius-pill);
		background: var(--surface);
	}

	.failed .marker {
		border: 0;
		background: var(--danger-soft);
		color: var(--danger);
	}

	.pulse {
		width: 10px;
		height: 10px;
		border-radius: var(--radius-pill);
		background: var(--accent);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
		padding-top: 3px;
	}

	.failed .text {
		gap: 2px;
	}

	.name {
		overflow: hidden;
		color: var(--text);
		font: 400 13px/1.3 var(--font-mono);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.detail {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.bar {
		height: 6px;
		overflow: hidden;
		border-radius: var(--radius-pill);
		background: var(--surface-sunken);
	}

	.fill {
		display: block;
		height: 100%;
		border-radius: var(--radius-pill);
		background: var(--accent);
	}

	@media (prefers-reduced-motion: no-preference) {
		.pulse {
			animation: pulse 1200ms ease-in-out infinite alternate;
		}

		.fill {
			transition: width 200ms ease;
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
</style>
