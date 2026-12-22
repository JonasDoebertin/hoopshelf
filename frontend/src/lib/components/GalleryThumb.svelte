<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import Image from '@lucide/svelte/icons/image';
	import Spline from '@lucide/svelte/icons/spline';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { THUMB_MAX_PX } from './image-size.js';

	type Props = {
		image: components['schemas']['ImageOut'];
		/** Names the design the image previews, or the pattern a photo shows. */
		label: string;
		cover?: boolean;
		onsetcover?: () => void;
	};

	let { image, label, cover = false, onsetcover }: Props = $props();

	const KindIcon = $derived(image.kind === 'photo' ? Image : Spline);
	const kindLabel = $derived(
		image.kind === 'photo' ? t('galleryThumb.photo') : t('galleryThumb.stitch')
	);
</script>

<div class="gallery-thumb">
	<span class="frame {image.kind}">
		<img
			src={image.thumb_url}
			alt={label}
			loading="lazy"
			width={THUMB_MAX_PX}
			height={THUMB_MAX_PX}
		/>
		{#if cover}
			<span class="cover-marker">
				<Check size={12} strokeWidth={3} aria-hidden="true" />
				{t('galleryThumb.cover')}
			</span>
		{/if}
	</span>
	<span class="caption">
		<KindIcon size={14} aria-hidden="true" />
		{kindLabel}
	</span>
	{#if !cover && onsetcover}
		<button
			type="button"
			class="set-cover touch-target"
			aria-label={t('galleryThumb.setCoverOf', { image: label })}
			onclick={onsetcover}
		>
			{t('galleryThumb.setCover')}
		</button>
	{/if}
</div>

<style>
	.gallery-thumb {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 6px;
		min-width: 0;
	}

	.frame {
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 100%;
		aspect-ratio: 4 / 3;
		overflow: hidden;
		border: 1px solid var(--border);
		border-radius: 10px;
		background: var(--surface-sunken);
	}

	.frame.stitch {
		padding: 8px;
		background: var(--surface);
	}

	img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.cover-marker {
		position: absolute;
		top: 6px;
		right: 6px;
		display: inline-flex;
		align-items: center;
		gap: 4px;
		padding: 3px 8px;
		border-radius: var(--radius-pill);
		background: var(--accent);
		color: var(--text-inverse);
		font: 700 12px/1.3 var(--font-body);
	}

	.caption {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		min-width: 0;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.set-cover {
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--accent-ink);
		font: 600 13px/1.3 var(--font-body);
		cursor: pointer;
	}

	.set-cover:hover {
		text-decoration: underline;
	}

	.set-cover:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 2px;
	}
</style>
