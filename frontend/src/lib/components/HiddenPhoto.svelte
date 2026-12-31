<script lang="ts">
	import EyeOff from '@lucide/svelte/icons/eye-off';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { THUMB_MAX_PX } from './image-size.js';

	type Props = {
		image: components['schemas']['ImageOut'];
		/** The name of the photo's file. */
		fileName: string;
		onshowagain: () => void;
	};

	let { image, fileName, onshowagain }: Props = $props();
</script>

<div class="hidden-photo">
	<span class="frame">
		<img
			src={image.thumb_url}
			alt={fileName}
			loading="lazy"
			width={THUMB_MAX_PX}
			height={THUMB_MAX_PX}
		/>
		<span class="marker" aria-hidden="true"><EyeOff size={14} /></span>
	</span>
	<button
		type="button"
		class="show-again touch-target"
		aria-label={t('editor.photo.showAgainOf', { photo: fileName })}
		onclick={onshowagain}
	>
		{t('editor.photo.showAgain')}
	</button>
</div>

<style>
	.hidden-photo {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 6px;
		min-width: 0;
	}

	.frame {
		position: relative;
		width: 100%;
		aspect-ratio: 4 / 3;
		overflow: hidden;
		border: 1px solid var(--border);
		border-radius: 10px;
		background: var(--surface-sunken);
	}

	img {
		width: 100%;
		height: 100%;
		object-fit: contain;
		opacity: 0.4;
	}

	.marker {
		position: absolute;
		top: 6px;
		right: 6px;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 24px;
		height: 24px;
		border-radius: var(--radius-pill);
		background: var(--surface);
		color: var(--text-muted);
	}

	.show-again {
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--accent-ink);
		font: 600 13px/1.3 var(--font-body);
		text-align: start;
		cursor: pointer;
	}

	.show-again:hover {
		text-decoration: underline;
	}

	.show-again:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 2px;
	}
</style>
