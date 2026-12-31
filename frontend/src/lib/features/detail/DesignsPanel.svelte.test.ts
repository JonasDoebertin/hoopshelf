import { page, userEvent } from 'vitest/browser';
import { beforeEach, describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import { instructionFixture } from '#lib/components/instruction.fixture.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import DesignsPanel from './DesignsPanel.svelte';
import { DESIGNS_VIEW_STORAGE_KEY } from './designs-view.js';

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

let nextId = 1;

function file(name: string, isPreferred = false): FileOut {
	const id = nextId++;
	return {
		id,
		name,
		format: name.split('.').pop()!.toUpperCase(),
		kind: 'embroidery',
		companion_ids: [],
		archive_name: null,
		is_preferred: isPreferred,
		is_added: false,
		can_rename: false,
		size_bytes: 42 * 1024,
		download_url: `/api/files/${id}/download`
	};
}

function design(name: string, extra: Partial<DesignOut> = {}): DesignOut {
	const stem = name.replaceAll(' ', '_');
	return {
		id: nextId++,
		name,
		comment: '',
		pattern_title: '',
		width_mm: 94,
		height_mm: 98,
		stitch_count: 11204,
		color_count: 4,
		formats: ['EXP', 'PES'],
		missing_formats: [],
		duplicate_formats: [],
		needs_look: false,
		likely_match_design_id: null,
		instructions: [],
		image_id: null,
		thumb_url: null,
		files: [file(`${stem}.exp`, true), file(`${stem}.pes`)],
		...extra
	};
}

const letters = [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'O2'].map((letter) => design(`Letter ${letter}`));
const leaves = ['Oak leaf 10x10', 'Oak leaf 13x18', 'Maple leaf 10x10'].map((name) =>
	design(name, { comment: name === 'Oak leaf 10x10' ? 'Best on linen.' : '' })
);

describe('DesignsPanel', () => {
	beforeEach(() => {
		setLocale('en');
		localStorage.removeItem(DESIGNS_VIEW_STORAGE_KEY);
	});

	it('opens a large set in tiles, filters it and switches to details', async () => {
		await render(DesignsPanel, { designs: letters });

		const tiles = page.getByRole('button', { name: 'Tiles' });
		const details = page.getByRole('button', { name: 'Details' });
		await expect.element(tiles).toHaveAttribute('aria-pressed', 'true');
		await expect.element(page.getByText('27 designs')).toBeVisible();
		expect(page.getByRole('listitem').elements()).toHaveLength(27);
		await expect.element(page.getByRole('article')).not.toBeInTheDocument();

		await userEvent.fill(page.getByRole('searchbox', { name: 'Filter designs' }), 'm');
		expect(page.getByRole('listitem').elements()).toHaveLength(1);
		await expect.element(page.getByText('Letter M')).toBeVisible();

		await details.click();
		await expect.element(details).toHaveAttribute('aria-pressed', 'true');
		await expect.element(page.getByRole('article', { name: 'Letter M' })).toBeVisible();
		expect(page.getByRole('article').elements()).toHaveLength(1);
		expect(localStorage.getItem(DESIGNS_VIEW_STORAGE_KEY)).toBe('details');
	});

	it('remembers the view she chose for large sets', async () => {
		localStorage.setItem(DESIGNS_VIEW_STORAGE_KEY, 'details');
		await render(DesignsPanel, { designs: letters });

		await expect
			.element(page.getByRole('button', { name: 'Details' }))
			.toHaveAttribute('aria-pressed', 'true');
		expect(page.getByRole('article').elements()).toHaveLength(27);
	});

	it('offers the files of a tile in a menu', async () => {
		await render(DesignsPanel, { designs: letters });

		await page.getByRole('button', { name: 'Files of Letter M' }).click();

		const items = page.getByRole('menuitem');
		await expect.element(items.nth(0)).toHaveTextContent('Letter_M.exp');
		await expect.element(items.nth(1)).toHaveTextContent('Letter_M.pes');
		await expect.element(items.nth(0)).toHaveAttribute('download');
	});

	it('sets the instructions of a tile apart below its files', async () => {
		const [first, ...rest] = letters;
		const pdf = instructionFixture(901, 'Letter_A.pdf');
		await render(DesignsPanel, { designs: [{ ...first, instructions: [pdf] }, ...rest] });

		await page.getByRole('button', { name: 'Files of Letter A' }).click();

		await expect.element(page.getByRole('separator')).toHaveLength(1);
		const entry = page.getByRole('menuitem').last();
		await expect.element(entry).toHaveTextContent('Letter_A.pdf');
		await expect.element(entry).toHaveAttribute('target', '_blank');
		await expect.element(entry).not.toHaveAttribute('download');
	});

	it('treats 12 designs as a small set and 13 as a large one', async () => {
		const twelve = await render(DesignsPanel, { designs: letters.slice(0, 12) });
		expect(page.getByRole('article').elements()).toHaveLength(12);
		await expect.element(page.getByRole('searchbox')).not.toBeInTheDocument();
		await twelve.unmount();

		await render(DesignsPanel, { designs: letters.slice(0, 13) });
		await expect.element(page.getByRole('searchbox', { name: 'Filter designs' })).toBeVisible();
		await expect
			.element(page.getByRole('button', { name: 'Tiles' }))
			.toHaveAttribute('aria-pressed', 'true');
	});

	it('shows a small set in details without a filter or a view switch', async () => {
		localStorage.setItem(DESIGNS_VIEW_STORAGE_KEY, 'tiles');
		await render(DesignsPanel, { designs: leaves });

		expect(page.getByRole('article').elements()).toHaveLength(3);
		await expect.element(page.getByRole('searchbox')).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: 'Tiles' })).not.toBeInTheDocument();
		await expect.element(page.getByText('9.4 x 9.8 cm · 4 colors').first()).toBeVisible();
		await expect.element(page.getByText('11,204 stitches').first()).toBeVisible();
		await expect.element(page.getByText('Best on linen.')).toBeVisible();

		const oak = page.getByRole('article', { name: 'Oak leaf 10x10' });
		const downloads = oak.getByRole('link', { name: /^Download/ });
		await expect.element(downloads.nth(0)).toHaveAccessibleName('Download Oak_leaf_10x10.exp');
	});
});
