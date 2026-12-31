import { page, userEvent } from 'vitest/browser';
import { beforeEach, describe, expect, it, onTestFinished } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import PhoneGallery from './PhoneGallery.svelte';

type ImageOut = components['schemas']['ImageOut'];

const PIXEL =
	'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="4" height="3"/%3E';

function image(id: number, kind: 'photo' | 'stitch', isCover = false): ImageOut {
	return {
		id,
		kind,
		is_cover: isCover,
		file: null,
		design_id: kind === 'stitch' ? id : null,
		file_id: null,
		thumb_url: PIXEL,
		full_url: PIXEL
	};
}

const sevenImages = [
	image(2, 'stitch'),
	image(1, 'photo', true),
	...[3, 4, 5, 6, 7].map((id) => image(id, 'stitch'))
];

const slides = () => page.getByRole('region', { name: 'Previews' }).getByRole('list');

describe('PhoneGallery', () => {
	beforeEach(async () => {
		setLocale('en');
		await page.viewport(390, 844);
	});

	it('counts along as she swipes to the next preview', async () => {
		await render(PhoneGallery, { images: sevenImages, designs: [], title: 'Autumn Leaves' });
		await expect.element(page.getByText('1 / 7')).toBeVisible();

		const list = slides().element() as HTMLElement;
		list.scrollTo({ left: list.clientWidth, behavior: 'instant' });

		await expect.element(page.getByText('2 / 7')).toBeVisible();
	});

	it('shows the cover first', async () => {
		await render(PhoneGallery, { images: sevenImages, designs: [], title: 'Autumn Leaves' });

		await expect
			.element(slides().getByRole('listitem').first().getByRole('img'))
			.toHaveAccessibleName('Photo of Autumn Leaves');
	});

	it('steps through the previews with the arrow keys', async () => {
		await render(PhoneGallery, { images: sevenImages, designs: [], title: 'Autumn Leaves' });

		(slides().element() as HTMLElement).focus();
		await userEvent.keyboard('{ArrowRight}');
		await expect.element(page.getByText('2 / 7')).toBeVisible();

		await userEvent.keyboard('{End}');
		await expect.element(page.getByText('7 / 7')).toBeVisible();
	});

	it('counts every arrow key she presses while the previews still slide', async () => {
		await render(PhoneGallery, { images: sevenImages, designs: [], title: 'Autumn Leaves' });

		(slides().element() as HTMLElement).focus();
		await userEvent.keyboard('{ArrowRight}{ArrowRight}');

		await expect.element(page.getByText('3 / 7')).toBeVisible();
	});

	it('steps from where a swipe left her after an arrow key that went nowhere', async () => {
		const withoutScrollEnd = (event: Event) => event.stopPropagation();
		window.addEventListener('scrollend', withoutScrollEnd, true);
		onTestFinished(() => window.removeEventListener('scrollend', withoutScrollEnd, true));
		await render(PhoneGallery, { images: sevenImages, designs: [], title: 'Autumn Leaves' });
		const list = slides().element() as HTMLElement;

		list.focus();
		await userEvent.keyboard('{ArrowLeft}');
		list.scrollTo({ left: 3 * list.clientWidth, behavior: 'instant' });
		await expect.element(page.getByText('4 / 7')).toBeVisible();
		await userEvent.keyboard('{ArrowRight}');

		await expect.element(page.getByText('5 / 7')).toBeVisible();
	});

	it('names the list that takes the arrow keys', async () => {
		await render(PhoneGallery, { images: sevenImages, designs: [], title: 'Autumn Leaves' });

		await expect.element(slides()).toHaveAccessibleName('Previews');
	});

	it('leaves out the counter for a single image', async () => {
		await render(PhoneGallery, {
			images: [image(1, 'photo', true)],
			designs: [],
			title: 'Autumn Leaves'
		});

		await expect.element(page.getByRole('img')).toBeVisible();
		await expect.element(page.getByText('1 / 1')).not.toBeInTheDocument();
	});
});
