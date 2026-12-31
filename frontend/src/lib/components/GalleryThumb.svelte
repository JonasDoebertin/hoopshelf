<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import Image from '@lucide/svelte/icons/image';
	import Spline from '@lucide/svelte/icons/spline';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { PHOTO_MENU_WIDTH, type ActionMenuItem } from './action-menu.js';
	import ActionMenu from './ActionMenu.svelte';
	import { THUMB_MAX_PX } from './image-size.js';
	import PhotoMoreButton from './PhotoMoreButton.svelte';

	type Props = {
		image: components['schemas']['ImageOut'];
		/** Names the design the image previews, or the pattern a photo shows. */
		label: string;
		cover?: boolean;
		onsetcover?: () => void;
		/** The actions of a photo, which open as a menu. */
		actions?: ActionMenuItem[];
		/** Offers the actions somewhere else, such as a bottom sheet on the phone. */
		onactions?: () => void;
		/** An action of the photo is being stored. */
		busy?: boolean;
		/** Leaves out where a photo comes from, for the narrow strip of the phone. */
		shortCaption?: boolean;
	};

	let {
		image,
		label,
		cover = false,
		onsetcover,
		actions,
		onactions,
		busy = false,
		shortCaption = false
	}: Props = $props();

	const KindIcon = $derived(image.kind === 'photo' ? Image : Spline);
	const kindLabel = $derived.by(() => {
		if (image.kind === 'stitch') return t('galleryThumb.stitch');
		if (shortCaption) return t('galleryThumb.photoShort');
		return image.file?.is_added ? t('addedByYou') : t('galleryThumb.photo');
	});
	const actionsLabel = $derived(t('editor.photo.actions', { photo: image.file?.name ?? label }));
</script>

<div class="gallery-thumb">
	<div class="picture">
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
		{#if onactions}
			<span class="more">
				<PhotoMoreButton label={actionsLabel} {busy} aria-haspopup="dialog" onclick={onactions} />
			</span>
		{:else if actions}
			<span class="more">
				<ActionMenu items={actions} label={actionsLabel} width={PHOTO_MENU_WIDTH}>
					{#snippet trigger({ props, open })}
						<PhotoMoreButton {...props} label={actionsLabel} {open} {busy} />
					{/snippet}
				</ActionMenu>
			</span>
		{/if}
	</div>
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

	.picture {
		position: relative;
		width: 100%;
	}

	.more {
		position: absolute;
		right: 0;
		bottom: 0;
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
		align-items: flex-start;
		gap: 5px;
		min-width: 0;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.caption > :global(svg) {
		flex-shrink: 0;
		margin-top: 1.5px;
	}

	.set-cover {
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--accent-ink);
		font: 600 13px/1.3 var(--font-body);
		text-align: start;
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
