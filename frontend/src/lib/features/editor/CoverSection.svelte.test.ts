import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternDetail } from '#lib/api/patterns.js';
import type { components } from '#lib/api/schema.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { createEditor, type EditorClient } from '#lib/stores/editor.svelte.js';
import CoverSection from './CoverSection.svelte';

vi.mock('$app/navigation', () => ({
	goto: vi.fn(() => Promise.resolve()),
	invalidate: vi.fn(() => Promise.resolve())
}));

type ImageOut = components['schemas']['ImageOut'];

const PIXEL =
	'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="4" height="3"/%3E';

function photo(id: number, name: string, isAdded = false): ImageOut {
	return {
		id,
		kind: 'photo',
		is_cover: id === 1,
		design_id: null,
		file_id: id * 10,
		file: { name, is_added: isAdded, download_url: `/api/files/${id * 10}/download` },
		thumb_url: PIXEL,
		full_url: PIXEL
	};
}

function stitch(id: number): ImageOut {
	return {
		id,
		kind: 'stitch',
		is_cover: false,
		design_id: id,
		file_id: null,
		file: null,
		thumb_url: PIXEL,
		full_url: PIXEL
	};
}

const hoop = photo(1, 'Hoop.jpg');
const towel = photo(2, 'Towel.jpg');
const mine = photo(3, 'Mine.jpg', true);

function patternWith(images: ImageOut[], hiddenPhotos: ImageOut[] = []): PatternDetail {
	return {
		id: 1,
		title: 'Autumn Leaves',
		cover: null,
		category: null,
		tags: [],
		notes: '',
		designs: [],
		images,
		hidden_photos: hiddenPhotos
	} as unknown as PatternDetail;
}

async function show(
	pattern: PatternDetail,
	client: Partial<EditorClient> = {},
	{ phone = false } = {}
) {
	const editor = createEditor(pattern, {
		refreshLibrary: () => Promise.resolve(),
		...client
	} as EditorClient);
	const { container } = await render(CoverSection, { editor, phone });
	return { editor, container };
}

const actionsOf = (name: string) => page.getByRole('button', { name: `More actions for ${name}` });

describe('CoverSection', () => {
	beforeEach(async () => {
		setLocale('en');
		await page.viewport(1280, 900);
	});

	it('hides a photo from the ZIP and moves focus to where it can be shown again', async () => {
		const setPhotoHidden = vi.fn(() => Promise.resolve(patternWith([hoop], [towel])));
		await show(patternWith([hoop, towel]), { setPhotoHidden });

		await actionsOf('Towel.jpg').click();
		await page.getByRole('menuitem', { name: 'Hide photo' }).click();

		expect(setPhotoHidden).toHaveBeenCalledExactlyOnceWith(2, true);
		const toggle = page.getByRole('button', { name: 'Hidden photos (1)' });
		await expect.element(toggle).toHaveFocus();
		await expect.element(toggle).toHaveAttribute('aria-expanded', 'false');
		await expect.element(actionsOf('Towel.jpg')).not.toBeInTheDocument();
	});

	it('shows a hidden photo again', async () => {
		const setPhotoHidden = vi.fn(() => Promise.resolve(patternWith([hoop, towel])));
		await show(patternWith([hoop], [towel]), { setPhotoHidden });

		await page.getByRole('button', { name: 'Hidden photos (1)' }).click();
		await page.getByRole('button', { name: 'Show again: Towel.jpg' }).click();

		expect(setPhotoHidden).toHaveBeenCalledExactlyOnceWith(2, false);
		await expect.element(actionsOf('Towel.jpg')).toBeVisible();
		await expect
			.element(page.getByRole('heading', { name: 'Images in this pattern' }))
			.toHaveFocus();
	});

	it('asks before it deletes a photo someone added', async () => {
		const deleteFile = vi.fn(() => Promise.resolve(patternWith([hoop])));
		await show(patternWith([hoop, mine]), { deleteFile });
		await expect.element(page.getByText('Added by you')).toBeVisible();

		await actionsOf('Mine.jpg').click();
		await page.getByRole('menuitem', { name: 'Delete photo' }).click();
		const dialog = page.getByRole('dialog', { name: 'Delete this photo?' });
		await expect.element(dialog).toHaveAccessibleDescription(/original ZIP has no copy/);
		expect(deleteFile).not.toHaveBeenCalled();
		await dialog.getByRole('button', { name: 'Delete photo' }).click();

		expect(deleteFile).toHaveBeenCalledExactlyOnceWith(30);
		await expect.element(dialog).not.toBeInTheDocument();
	});

	it('offers no menu for a stitch preview', async () => {
		await show(patternWith([hoop, stitch(5)]));

		await expect.element(page.getByText('Stitch preview')).toBeVisible();
		expect(page.getByRole('button', { name: /^More actions/ }).elements()).toHaveLength(1);
	});

	it('keeps the photos on their way in view', async () => {
		const stitches = [4, 5, 6, 7, 8].map(stitch);
		const { container } = await show(patternWith([hoop, ...stitches]), {
			addFile: () => new Promise(() => {})
		});
		await expect.element(page.getByRole('button', { name: 'Show all' })).not.toBeInTheDocument();

		const input = container.querySelector<HTMLInputElement>('input[type="file"]')!;
		const transfer = new DataTransfer();
		transfer.items.add(new File(['pixels'], 'New.jpg'));
		transfer.items.add(new File(['pixels'], 'IMG_2047.heic'));
		input.files = transfer.files;
		input.dispatchEvent(new Event('change', { bubbles: true }));

		await expect
			.element(page.getByRole('progressbar', { name: 'Uploading New.jpg' }))
			.toBeVisible();
		await expect.element(page.getByText('IMG_2047.heic')).toBeVisible();
		await expect
			.element(page.getByRole('button', { name: 'Show all, 2 more images' }))
			.toBeVisible();

		await page.getByRole('button', { name: 'Dismiss IMG_2047.heic' }).click();
		await expect.element(page.getByText('IMG_2047.heic')).not.toBeInTheDocument();
	});

	it('offers the actions in a sheet on the phone', async () => {
		await page.viewport(390, 844);
		await show(patternWith([hoop, mine]), {}, { phone: true });

		await actionsOf('Mine.jpg').click();

		const sheet = page.getByRole('dialog', { name: 'Mine.jpg' });
		await expect.element(sheet).toHaveAccessibleDescription('Added by you');
		await expect.element(sheet.getByRole('button', { name: 'Set as cover' })).toBeVisible();
	});
});
