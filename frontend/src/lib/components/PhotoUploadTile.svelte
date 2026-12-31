<script lang="ts">
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		fileName: string;
		/** The part that has been sent, from 0 to 1. */
		fraction: number;
	};

	let { fileName, fraction }: Props = $props();

	const RADIUS = 16.2;
	const LENGTH = 2 * Math.PI * RADIUS;

	const percent = $derived(Math.round(fraction * 100));
</script>

<div class="photo-upload-tile">
	<div
		class="box"
		role="progressbar"
		aria-label={t('fileUpload.label', { file: fileName })}
		aria-valuemin={0}
		aria-valuemax={100}
		aria-valuenow={percent}
	>
		<svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
			<circle class="track" cx="18" cy="18" r={RADIUS} />
			<circle
				class="progress"
				cx="18"
				cy="18"
				r={RADIUS}
				stroke-dasharray={LENGTH}
				stroke-dashoffset={LENGTH * (1 - fraction)}
			/>
		</svg>
	</div>
	<span class="label">{t('fileUpload.uploading')}</span>
</div>

<style>
	.photo-upload-tile {
		display: flex;
		flex-direction: column;
		gap: 6px;
		min-width: 0;
	}

	.box {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 100%;
		aspect-ratio: 4 / 3;
		border: 1px solid var(--border);
		border-radius: 10px;
		background: var(--surface-sunken);
	}

	svg {
		transform: rotate(-90deg);
	}

	circle {
		fill: none;
		stroke-width: 3.6;
	}

	.track {
		stroke: var(--border-strong);
	}

	.progress {
		stroke: var(--accent);
	}

	.label {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	@media (prefers-reduced-motion: no-preference) {
		.progress {
			transition: stroke-dashoffset 200ms ease;
		}
	}
</style>
