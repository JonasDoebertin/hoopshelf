import type { components } from '#lib/api/schema.js';
import { t } from '#lib/i18n/index.svelte.js';

type ImageOut = components['schemas']['ImageOut'];
type DesignOut = components['schemas']['DesignOut'];

/** The cover first, then the photos, then the stitch previews. */
export function galleryOrder(images: ImageOut[]): ImageOut[] {
	return [...images].sort(
		(a, b) =>
			Number(b.is_cover) - Number(a.is_cover) ||
			Number(b.kind === 'photo') - Number(a.kind === 'photo')
	);
}

/** Names an image after the design it previews, or a photo after the pattern it shows. */
export function imageLabel(image: ImageOut, designs: DesignOut[], title: string): string {
	if (image.kind === 'photo') return t('gallery.photoOf', { title });
	return designs.find(({ id }) => id === image.design_id)?.name ?? title;
}

/** "1 photo from the ZIP · 6 stitch previews", leaving out a part whose count is 0. */
export function galleryCaption(images: ImageOut[]): string {
	const photoCount = images.filter(({ kind }) => kind === 'photo').length;
	const stitchCount = images.length - photoCount;
	return [
		photoCount > 0 && t('detail.gallery.photos', { count: photoCount }),
		stitchCount > 0 && t('detail.gallery.stitches', { count: stitchCount })
	]
		.filter(Boolean)
		.join(' · ');
}
