<script lang="ts">
	import { tick } from 'svelte';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronUp from '@lucide/svelte/icons/chevron-up';
	import ImageIcon from '@lucide/svelte/icons/image';
	import ImagePlus from '@lucide/svelte/icons/image-plus';
	import type { components } from '#lib/api/schema.js';
	import type { ActionMenuItem } from '#lib/components/action-menu.js';
	import AddPhotosTile from '#lib/components/AddPhotosTile.svelte';
	import Button from '#lib/components/Button.svelte';
	import GalleryMoreTile from '#lib/components/GalleryMoreTile.svelte';
	import GalleryThumb from '#lib/components/GalleryThumb.svelte';
	import HiddenPhoto from '#lib/components/HiddenPhoto.svelte';
	import { FULL_MAX_PX } from '#lib/components/image-size.js';
	import PhotoUploadTile from '#lib/components/PhotoUploadTile.svelte';
	import { takeChosenFiles } from '#lib/components/zip-picker.js';
	import ActionSheet from '#lib/features/ActionSheet.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { imageLabel } from '#lib/features/detail/gallery.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import AdditionRows from './AdditionRows.svelte';
	import EditorSection from './EditorSection.svelte';
	import { PHOTO_ACCEPT, photoActions, type PhotoFile } from './photo-actions.js';

	type ImageOut = components['schemas']['ImageOut'];
	type Photo = ImageOut & { file: PhotoFile };

	type Props = {
		editor: Editor;
		phone: boolean;
	};

	let { editor, phone }: Props = $props();

	const VISIBLE_THUMBS = 6;

	const id = $props.id();
	let showAll = $state(false);
	let showsHidden = $state(false);
	let picker = $state<HTMLInputElement>();
	let imagesHeading = $state<HTMLElement>();
	let hiddenToggle = $state<HTMLElement>();
	let gallery = $state<HTMLElement>();
	let sheetPhoto = $state<Photo | null>(null);
	let photoToDelete = $state<ImageOut | null>(null);
	let confirmingDelete = $state(false);
	let deleting = $state(false);
	let changingPhotoId = $state<number | null>(null);

	const images = $derived(editor.pattern.images);
	const photos = $derived(images.filter(({ kind }) => kind === 'photo'));
	const stitches = $derived(images.filter(({ kind }) => kind === 'stitch'));
	const hiddenPhotos = $derived(editor.pattern.hidden_photos);
	const uploading = $derived(editor.additions.uploadingPhotos);
	const coverImage = $derived(images.find((image) => image.id === editor.coverImageId) ?? null);
	const coverSrc = $derived(coverImage?.full_url ?? editor.pattern.cover?.thumb_url ?? null);
	const coverIsStitch = $derived(
		(coverImage?.kind ?? editor.pattern.cover?.kind) === 'stitch' && coverSrc !== null
	);
	const collapsed = $derived(!showAll && images.length + uploading.length > VISIBLE_THUMBS);
	const visibleThumbs = $derived(collapsed ? VISIBLE_THUMBS - 1 : Infinity);
	const shownPhotos = $derived(photos.slice(0, visibleThumbs));
	const shownStitches = $derived(
		stitches.slice(0, Math.max(0, visibleThumbs - photos.length - uploading.length))
	);
	const leftOutCount = $derived(images.length - shownPhotos.length - shownStitches.length);

	const isPhoto = (image: ImageOut): image is Photo => image.file !== null;

	/** The photos she adds stay in view, also in a gallery that shows only its first images. */
	async function addPhotos(files: File[]) {
		editor.additions.add(files, 'photo');
		if (photos.length + uploading.length >= VISIBLE_THUMBS) showAll = true;
		await tick();
		gallery?.querySelector('.uploading')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
	}

	function actionsFor(image: Photo): ActionMenuItem[] {
		return photoActions(image.file, {
			isCover: image.id === editor.coverImageId,
			onsetcover: () => editor.setCover(image.id),
			onhide: () => void hide(image),
			ondelete: () => {
				photoToDelete = image;
				confirmingDelete = true;
			}
		});
	}

	async function change(image: ImageOut, request: () => Promise<boolean>): Promise<boolean> {
		if (changingPhotoId !== null) return false;
		changingPhotoId = image.id;
		try {
			return await request();
		} finally {
			changingPhotoId = null;
		}
	}

	/** The photo leaves the gallery, so focus follows it to where she can bring it back. */
	async function hide(image: ImageOut) {
		if (!(await change(image, () => editor.setPhotoHidden(image.id, true)))) return;
		await tick();
		hiddenToggle?.focus();
	}

	async function showAgain(image: ImageOut) {
		if (!(await change(image, () => editor.setPhotoHidden(image.id, false)))) return;
		await tick();
		(hiddenToggle ?? imagesHeading)?.focus();
	}

	async function deletePhoto() {
		const image = photoToDelete;
		const fileId = image?.file_id;
		if (!image || fileId == null) return;
		deleting = true;
		try {
			if (!(await change(image, () => editor.deleteFile(fileId)))) return;
		} finally {
			deleting = false;
		}
		confirmingDelete = false;
		await tick();
		imagesHeading?.focus();
	}
</script>

{#snippet thumb(image: ImageOut)}
	<li>
		<GalleryThumb
			{image}
			label={imageLabel(image, editor.pattern.designs, editor.title)}
			cover={image.id === editor.coverImageId}
			onsetcover={() => editor.setCover(image.id)}
			actions={isPhoto(image) && !phone ? actionsFor(image) : undefined}
			onactions={isPhoto(image) && phone ? () => (sheetPhoto = image) : undefined}
			busy={changingPhotoId === image.id}
			shortCaption={phone}
		/>
	</li>
{/snippet}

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
		<div class="gallery" bind:this={gallery}>
			<div class="gallery-head">
				<h3 class="gallery-label" tabindex="-1" bind:this={imagesHeading}>
					{t('editor.cover.images')}
				</h3>
				{#if !phone}
					<Button type="secondary" size="sm" icon={ImagePlus} onclick={() => picker?.click()}>
						{t('editor.cover.addPhotos')}
					</Button>
				{/if}
			</div>
			{#if phone || images.length + uploading.length > 0}
				<ul class="thumbs">
					{#if phone}
						<li><AddPhotosTile onclick={() => picker?.click()} /></li>
					{/if}
					{#each shownPhotos as image (image.id)}
						{@render thumb(image)}
					{/each}
					{#each uploading as { id: additionId, file, fraction } (additionId)}
						<li class="uploading"><PhotoUploadTile fileName={file.name} {fraction} /></li>
					{/each}
					{#each shownStitches as image (image.id)}
						{@render thumb(image)}
					{/each}
					{#if collapsed}
						<li>
							<GalleryMoreTile count={leftOutCount} onshowall={() => (showAll = true)} />
						</li>
					{/if}
				</ul>
			{/if}
			<AdditionRows additions={editor.additions} items={editor.additions.failedPhotos} />
			{#if hiddenPhotos.length > 0}
				<div class="hidden-photos">
					<button
						type="button"
						class="hidden-toggle"
						aria-expanded={showsHidden}
						aria-controls="{id}-hidden"
						bind:this={hiddenToggle}
						onclick={() => (showsHidden = !showsHidden)}
					>
						{#if showsHidden}
							<ChevronUp size={18} aria-hidden="true" />
						{:else}
							<ChevronDown size={18} aria-hidden="true" />
						{/if}
						{t('editor.cover.hiddenPhotos', { count: hiddenPhotos.length })}
					</button>
					<ul class="thumbs" id="{id}-hidden" hidden={!showsHidden}>
						{#each hiddenPhotos as image (image.id)}
							<li>
								<HiddenPhoto
									{image}
									fileName={image.file?.name ?? ''}
									onshowagain={() => void showAgain(image)}
								/>
							</li>
						{/each}
					</ul>
				</div>
			{/if}
		</div>
		<input
			bind:this={picker}
			type="file"
			accept={PHOTO_ACCEPT}
			multiple
			hidden
			data-testid="add-photos-input"
			onchange={(event) => void addPhotos(takeChosenFiles(event.currentTarget))}
		/>
	</div>
</EditorSection>

{#if sheetPhoto}
	<ActionSheet
		title={sheetPhoto.file.name}
		fileTitle
		text={sheetPhoto.file.is_added ? t('addedByYou') : t('galleryThumb.photo')}
		actions={actionsFor(sheetPhoto)}
		onclose={() => (sheetPhoto = null)}
	/>
{/if}

<ConfirmPrompt
	bind:open={confirmingDelete}
	tone="danger"
	title={t('editor.deletePhotoPrompt.title')}
	text={t('editor.deletePhotoPrompt.text')}
	confirmLabel={t('editor.photo.delete')}
	cancelLabel={t('common.cancel')}
	confirming={deleting}
	onconfirm={deletePhoto}
/>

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

	.gallery-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}

	.gallery-label:focus,
	.hidden-toggle:focus {
		outline: none;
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

	.hidden-photos {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 8px;
	}

	.hidden-photos .thumbs {
		width: 100%;
	}

	.thumbs[hidden] {
		display: none;
	}

	.hidden-toggle {
		display: flex;
		align-items: center;
		gap: 6px;
		height: 44px;
		padding: 0 8px 0 0;
		border: 0;
		border-radius: 8px;
		background: transparent;
		color: var(--text-muted);
		font: 600 14px/1.3 var(--font-body);
		cursor: pointer;
	}

	.hidden-toggle:hover {
		color: var(--text);
	}

	.hidden-toggle:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 0;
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

		.gallery {
			gap: 12px;
		}

		.gallery-head {
			position: relative;
			height: 0;
			margin-bottom: -12px;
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

		.hidden-photos .thumbs {
			width: auto;
			max-width: calc(100% + 32px);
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

		/* Keeps clear of the enlarged hit areas of the thumbnails above. */
		.hidden-photos {
			margin-top: 4px;
		}
	}
</style>
