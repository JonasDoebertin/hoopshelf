<script lang="ts">
	import ImageIcon from '@lucide/svelte/icons/image';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';

	type ImageOut = components['schemas']['ImageOut'];
	type DesignOut = components['schemas']['DesignOut'];

	type Props = {
		images: ImageOut[];
		designs: DesignOut[];
	};

	let { images, designs }: Props = $props();

	const STRIP_TILES = 7;

	/** The cover first, then the photos, then the stitch previews. */
	const ordered = $derived(
		[...images].sort(
			(a, b) =>
				Number(b.is_cover) - Number(a.is_cover) ||
				Number(b.kind === 'photo') - Number(a.kind === 'photo')
		)
	);
	let selectedId = $state<number | null>(null);
	let showingAll = $state(false);

	const selected = $derived(ordered.find(({ id }) => id === selectedId) ?? ordered[0]);
	const overflows = $derived(!showingAll && ordered.length > STRIP_TILES);
	const stripImages = $derived(overflows ? ordered.slice(0, STRIP_TILES - 1) : ordered);
	const hiddenCount = $derived(ordered.length - stripImages.length);
	const photoCount = $derived(images.filter(({ kind }) => kind === 'photo').length);
	const caption = $derived(
		[
			photoCount > 0 && t('detail.gallery.photos', { count: photoCount }),
			images.length > photoCount &&
				t('detail.gallery.stitches', { count: images.length - photoCount })
		]
			.filter(Boolean)
			.join(' · ')
	);

	function labelOf(image: ImageOut): string {
		if (image.kind === 'photo') return t('galleryThumb.photo');
		return designs.find(({ id }) => id === image.design_id)?.name ?? t('galleryThumb.stitch');
	}
</script>

<div class="gallery">
	<div class="large" class:stitch={selected?.kind === 'stitch'}>
		{#if selected}
			<img src={selected.full_url} alt={labelOf(selected)} />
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
						<img src={image.thumb_url} alt="" loading="lazy" />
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
		padding: 32px;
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
		padding: 8px;
		background: var(--surface);
	}

	.tile[aria-pressed='true'] {
		border: 2px solid var(--accent);
	}

	.tile.stitch[aria-pressed='true'] {
		padding: 7px;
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

	@media (max-width: 639px) {
		.large {
			height: 280px;
		}

		.strip {
			grid-template-columns: repeat(4, minmax(0, 1fr));
		}
	}
</style>
