<script lang="ts">
	import ImageIcon from '@lucide/svelte/icons/image';
	import type { components } from '#lib/api/schema.js';
	import { FULL_MAX_PX, THUMB_MAX_PX } from '#lib/components/image-size.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { galleryCaption, galleryOrder, imageLabel } from './gallery.js';

	type ImageOut = components['schemas']['ImageOut'];
	type DesignOut = components['schemas']['DesignOut'];

	type Props = {
		images: ImageOut[];
		designs: DesignOut[];
		/** The pattern title, for the photos. */
		title: string;
	};

	let { images, designs, title }: Props = $props();

	const STRIP_TILES = 7;

	const ordered = $derived(galleryOrder(images));
	let selectedId = $state<number | null>(null);
	let showingAll = $state(false);

	const selected = $derived(ordered.find(({ id }) => id === selectedId) ?? ordered[0]);
	const overflows = $derived(!showingAll && ordered.length > STRIP_TILES);
	const stripImages = $derived(overflows ? ordered.slice(0, STRIP_TILES - 1) : ordered);
	const hiddenCount = $derived(ordered.length - stripImages.length);
	const caption = $derived(galleryCaption(images));

	const labelOf = (image: ImageOut) => imageLabel(image, designs, title);
</script>

<div class="gallery">
	<div class="large" class:stitch={selected?.kind === 'stitch'}>
		{#if selected}
			<img
				src={selected.full_url}
				alt={labelOf(selected)}
				width={FULL_MAX_PX}
				height={FULL_MAX_PX}
			/>
		{:else}
			<ImageIcon size={40} aria-hidden="true" />
		{/if}
	</div>

	{#if ordered.length > 1}
		<ul class="strip">
			{#each stripImages as image (image.id)}
				<li>
					<button
						type="button"
						class="tile {image.kind}"
						aria-label={labelOf(image)}
						aria-pressed={image === selected}
						onclick={() => (selectedId = image.id)}
					>
						<img
							src={image.thumb_url}
							alt=""
							loading="lazy"
							width={THUMB_MAX_PX}
							height={THUMB_MAX_PX}
						/>
					</button>
				</li>
			{/each}
			{#if overflows}
				<li>
					<button
						type="button"
						class="tile more"
						aria-label={t('galleryMoreTile.showAllLabel', { count: hiddenCount })}
						onclick={() => (showingAll = true)}
					>
						<span class="more-count">{t('galleryMoreTile.count', { count: hiddenCount })}</span>
						<span class="more-label">{t('galleryMoreTile.previews', { count: hiddenCount })}</span>
					</button>
				</li>
			{/if}
		</ul>
	{/if}

	{#if caption}
		<p class="caption">{caption}</p>
	{/if}
</div>

<style>
	.gallery {
		display: flex;
		flex-direction: column;
		gap: 12px;
		min-width: 0;
	}

	.large {
		display: flex;
		align-items: center;
		justify-content: center;
		height: 440px;
		overflow: hidden;
		border-radius: 20px;
		background: var(--surface-sunken);
		color: var(--text-muted);
	}

	.large.stitch {
		padding: 24px;
		border: 1px solid var(--border);
		background: var(--surface);
	}

	.large img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.strip {
		display: grid;
		grid-template-columns: repeat(7, minmax(0, 1fr));
		gap: 10px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.tile {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		width: 100%;
		height: 76px;
		padding: 0;
		overflow: hidden;
		border: 1px solid var(--border);
		border-radius: 10px;
		background: var(--surface-sunken);
		cursor: pointer;
	}

	.tile.stitch {
		padding: 6px;
		background: var(--surface);
	}

	.tile[aria-pressed='true'] {
		border: 2px solid var(--accent);
	}

	.tile.stitch[aria-pressed='true'] {
		padding: 5px;
	}

	.tile:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.tile img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.tile.more {
		gap: 2px;
		color: var(--text-muted);
	}

	.more-count {
		font: 700 20px/1.2 var(--font-heading);
	}

	.more-label {
		font: 400 12px/1.3 var(--font-body);
	}

	.caption {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	@media (max-width: 1199px) {
		.large {
			height: 420px;
		}
	}
</style>
