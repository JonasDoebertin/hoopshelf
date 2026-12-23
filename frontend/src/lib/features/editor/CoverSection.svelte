<script lang="ts">
	import ImageIcon from '@lucide/svelte/icons/image';
	import GalleryMoreTile from '#lib/components/GalleryMoreTile.svelte';
	import GalleryThumb from '#lib/components/GalleryThumb.svelte';
	import { FULL_MAX_PX } from '#lib/components/image-size.js';
	import { imageLabel } from '#lib/features/detail/gallery.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import EditorSection from './EditorSection.svelte';

	type Props = {
		editor: Editor;
	};

	let { editor }: Props = $props();

	const VISIBLE_THUMBS = 6;

	let showAll = $state(false);

	const images = $derived(
		[...editor.pattern.images].sort(
			(a, b) => Number(a.kind === 'stitch') - Number(b.kind === 'stitch')
		)
	);
	const coverImage = $derived(images.find((image) => image.id === editor.coverImageId) ?? null);
	const coverSrc = $derived(coverImage?.full_url ?? editor.pattern.cover?.thumb_url ?? null);
	const coverIsStitch = $derived(
		(coverImage?.kind ?? editor.pattern.cover?.kind) === 'stitch' && coverSrc !== null
	);
	const collapsed = $derived(!showAll && images.length > VISIBLE_THUMBS);
	const shownImages = $derived(collapsed ? images.slice(0, VISIBLE_THUMBS - 1) : images);
</script>

<EditorSection title={t('editor.cover.title')} phoneHeading={false}>
	<div class="body">
		<span class="cover" class:stitch={coverIsStitch}>
			{#if coverSrc}
				<img
					src={coverSrc}
					alt={t('editor.cover.alt', { title: editor.title })}
					width={FULL_MAX_PX}
					height={FULL_MAX_PX}
				/>
			{:else}
				<ImageIcon size={40} aria-hidden="true" />
			{/if}
		</span>
		{#if images.length > 0}
			<div class="gallery">
				<h3 class="gallery-label">{t('editor.cover.images')}</h3>
				<ul class="thumbs">
					{#each shownImages as image (image.id)}
						<li>
							<GalleryThumb
								{image}
								label={imageLabel(image, editor.pattern.designs, editor.title)}
								cover={image.id === editor.coverImageId}
								onsetcover={() => editor.setCover(image.id)}
							/>
						</li>
					{/each}
					{#if collapsed}
						<li>
							<GalleryMoreTile
								count={images.length - shownImages.length}
								onshowall={() => (showAll = true)}
							/>
						</li>
					{/if}
				</ul>
			</div>
		{/if}
	</div>
</EditorSection>

<style>
	.body {
		display: flex;
		flex-direction: column;
		gap: 20px;
	}

	.cover {
		display: flex;
		align-items: center;
		justify-content: center;
		height: 280px;
		overflow: hidden;
		border-radius: 14px;
		background: var(--surface-sunken);
		color: var(--text-muted);
	}

	.cover.stitch {
		padding: 24px;
	}

	.cover img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.gallery {
		display: flex;
		flex-direction: column;
		gap: 20px;
		min-width: 0;
	}

	.gallery-label {
		margin: 0;
		color: var(--text);
		font: 600 14px/1.3 var(--font-body);
	}

	.thumbs {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 20px 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	@media (max-width: 639px) {
		.body {
			gap: 12px;
		}

		.cover {
			height: 220px;
		}

		.cover.stitch {
			padding: 16px;
		}

		.gallery-label {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip-path: inset(50%);
			white-space: nowrap;
		}

		.thumbs {
			display: flex;
			gap: 10px;
			margin: 0 -16px;
			padding: 0 16px 4px;
			overflow-x: auto;
			scroll-padding-inline: 16px;
			scroll-snap-type: x proximity;
		}

		.thumbs > li {
			flex: 0 0 104px;
			scroll-snap-align: start;
		}
	}

	@media (min-width: 640px) and (max-width: 1199px) {
		.body {
			display: grid;
			grid-template-columns: 300px minmax(0, 1fr);
			align-items: start;
		}

		.cover {
			height: 225px;
		}

		.gallery {
			gap: 12px;
		}

		.thumbs {
			gap: 14px 12px;
		}
	}
</style>
