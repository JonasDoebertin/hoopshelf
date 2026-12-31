import { page, userEvent } from 'vitest/browser';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternDetail } from '#lib/api/patterns.js';
import type { components } from '#lib/api/schema.js';
import { instructionFixture } from '#lib/components/instruction.fixture.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import PhoneDetailView from './PhoneDetailView.svelte';

const navigation = vi.hoisted(() => ({
	goto: vi.fn(() => Promise.resolve()),
	invalidate: vi.fn(() => Promise.resolve())
}));
const deletePattern = vi.hoisted(() => vi.fn(() => Promise.resolve()));

vi.mock('$app/navigation', () => navigation);
vi.mock('./back-to-library.svelte.js', () => ({ backToLibrary: () => () => undefined }));
vi.mock('#lib/api/editing.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api/editing.js')>()),
	deletePattern
}));

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

const KB = 1024;

function file(id: number, name: string, format: string, isPreferred: boolean): FileOut {
	return {
		id,
		name,
		format,
		kind: 'embroidery',
		companion_ids: [],
		archive_name: null,
		is_preferred: isPreferred,
		is_added: false,
		can_rename: false,
		size_bytes: 42 * KB,
		download_url: `/api/files/${id}/download`
	};
}

const oakLeaf: DesignOut = {
	id: 1,
	name: 'Oak leaf 10x10',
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
	files: [file(12, 'HB_eiche_100.exp', 'EXP', true), file(11, 'HB_eiche_100.pes', 'PES', false)]
};

const autumnLeaves: PatternDetail = {
	id: 1,
	title: 'Autumn Leaves Set',
	status: 'saved',
	category: { id: 2, name: 'Seasons' },
	tags: ['towel', 'gift'],
	notes: 'Linen, 30 wt',
	cover: null,
	created_at: '2026-12-18T10:00:00Z',
	design_count: 6,
	file_count: 27,
	zip_file_count: 27,
	formats: ['EXP', 'PES'],
	preferred_format: 'EXP',
	has_preferred_format: true,
	hoop_sizes: ['10x10'],
	match: null,
	zips: [
		{
			id: 1,
			name: 'Herbstblaetter_2026.zip',
			size_bytes: 5 * 1024 * 1024,
			other_pattern_count: 0,
			download_url: '/api/patterns/1/originals/1'
		}
	],
	motifs: [],
	designs_by_zip: [],
	asks_to_split: false,
	title_suggestion: {
		value: 'Autumn Leaves Set',
		source: 'zip_name',
		detail: 'Herbstblaetter_2026.zip'
	},
	images: [],
	hidden_photos: [],
	designs: [oakLeaf],
	instructions: [],
	other_files: [],
	needs_look_count: 0,
	duplicate_matches: [],
	downloads: [
		{ format: 'EXP', file_count: 6, total_bytes: 254 * KB, is_preferred: true },
		{ format: 'PES', file_count: 6, total_bytes: 260 * KB, is_preferred: false }
	],
	ai: null
};

function keepDownloadsInTheTest(event: MouseEvent) {
	if ((event.target as Element).closest('a[download]')) event.preventDefault();
}

describe('PhoneDetailView', () => {
	beforeEach(async () => {
		vi.clearAllMocks();
		setLocale('en');
		await page.viewport(390, 844);
		document.addEventListener('click', keepDownloadsInTheTest, { capture: true });
	});

	afterEach(() => {
		toasts.clear();
		document.removeEventListener('click', keepDownloadsInTheTest, { capture: true });
	});

	it('shows the category and tags under the title', async () => {
		await render(PhoneDetailView, { pattern: autumnLeaves });

		await expect
			.element(page.getByRole('heading', { level: 1, name: 'Autumn Leaves Set' }))
			.toBeVisible();
		await expect.element(page.getByText('Seasons · towel, gift')).toBeVisible();
		await expect
			.element(page.getByRole('link', { name: 'Edit' }))
			.toHaveAttribute('href', '/patterns/1/edit');
	});

	it('lists each design with its size, stitches and a download in her format', async () => {
		await render(PhoneDetailView, { pattern: autumnLeaves });

		const row = page.getByRole('article', { name: 'Oak leaf 10x10' });
		await expect.element(row.getByText('9.4 x 9.8 cm · 11,204 st.')).toBeVisible();
		const download = row.getByRole('link', { name: 'Download HB_eiche_100.exp' });
		await expect.element(download).toHaveAttribute('href', '/api/files/12/download');
		await expect.element(download).toHaveTextContent('EXP');
	});

	it('downloads all files of her format from the bar at the bottom', async () => {
		await render(PhoneDetailView, { pattern: autumnLeaves });

		const all = page.getByRole('link', { name: 'Download all as EXP' });
		await expect.element(all).toHaveAttribute('href', '/api/patterns/1/download?format=EXP');
		await expect.element(page.getByText('6 files · 254 KB')).toBeVisible();
		await all.click();

		expect(toasts.items.map((toast) => toast.text)).toEqual([
			'Downloading Autumn-Leaves-Set_EXP.zip · 6 files'
		]);
	});

	it('says so when the pattern has no designs and no other files', async () => {
		await render(PhoneDetailView, {
			pattern: { ...autumnLeaves, designs: [], other_files: [] }
		});

		await expect
			.element(page.getByRole('tabpanel'))
			.toHaveTextContent('This pattern has no embroidery designs.');
	});

	it('switches between designs, notes and instructions as tabs', async () => {
		await render(PhoneDetailView, { pattern: autumnLeaves });

		const designs = page.getByRole('tab', { name: 'Designs · 1' });
		const notes = page.getByRole('tab', { name: 'Notes' });
		const instructions = page.getByRole('tab', { name: 'Instructions' });
		await expect.element(designs).toHaveAttribute('aria-selected', 'true');
		await expect.element(notes).toHaveAttribute('tabindex', '-1');
		await expect.element(page.getByRole('tabpanel')).toHaveAccessibleName('Designs · 1');

		await notes.click();
		await expect.element(page.getByRole('tabpanel')).toHaveTextContent('Linen, 30 wt');

		await userEvent.keyboard('{ArrowRight}');
		await expect.element(instructions).toHaveFocus();
		await expect.element(page.getByRole('tabpanel')).toHaveTextContent('No instructions yet');

		await userEvent.keyboard('{ArrowRight}');
		await expect.element(designs).toHaveFocus();
		await userEvent.keyboard('{ArrowLeft}');
		await expect.element(instructions).toHaveAttribute('aria-selected', 'true');
		await userEvent.keyboard('{Home}');
		await expect.element(designs).toHaveAttribute('aria-selected', 'true');
	});

	it('lists the instructions of single designs by the name of the design', async () => {
		const pdf = instructionFixture(901, 'Sheet.pdf');
		const pattern = { ...autumnLeaves, designs: [{ ...oakLeaf, instructions: [pdf] }] };
		await render(PhoneDetailView, { pattern, section: 'instructions' });

		const list = page.getByRole('list', { name: 'For single designs' });
		await expect.element(list.getByRole('listitem')).toHaveTextContent('Oak leaf 10x10 Sheet.pdf');
		await expect.element(list.getByRole('link', { name: 'Open Sheet.pdf' })).toBeVisible();
		await expect.element(page.getByText('No instructions yet')).not.toBeInTheDocument();
	});

	it('names every original ZIP of a merged set', async () => {
		const [zip] = autumnLeaves.zips;
		const second = {
			...zip,
			id: 2,
			name: 'Kleine_Eichel.zip',
			download_url: '/api/patterns/1/originals/2'
		};
		await render(PhoneDetailView, { pattern: { ...autumnLeaves, zips: [zip, second] } });

		await page.getByRole('button', { name: 'More actions' }).click();
		const sheet = page.getByRole('dialog', { name: 'Autumn Leaves Set' });
		await expect.element(sheet.getByText('Original ZIPs')).toBeVisible();
		await expect
			.element(sheet.getByRole('link', { name: 'Herbstblaetter_2026.zip 5 MB' }))
			.toHaveAttribute('href', '/api/patterns/1/originals/1');
		await expect
			.element(sheet.getByRole('link', { name: 'Kleine_Eichel.zip 5 MB' }))
			.toHaveAttribute('href', '/api/patterns/1/originals/2');
	});

	it('offers the other formats, the original ZIP and delete in a sheet', async () => {
		await render(PhoneDetailView, { pattern: autumnLeaves });

		await page.getByRole('button', { name: 'More actions' }).click();
		const sheet = page.getByRole('dialog', { name: 'Autumn Leaves Set' });
		await expect
			.element(sheet.getByRole('link', { name: 'PES 6 files · 260 KB' }))
			.toHaveAttribute('href', '/api/patterns/1/download?format=PES');
		await expect
			.element(sheet.getByRole('link', { name: 'Original ZIP' }))
			.toHaveAttribute('href', '/api/patterns/1/originals/1');

		await sheet.getByRole('button', { name: 'Delete' }).click();
		const prompt = page.getByRole('dialog', { name: 'Delete “Autumn Leaves Set”?' });
		await expect
			.element(prompt)
			.toHaveAccessibleDescription(
				'6 designs, 27 files and the original ZIP are deleted. This can’t be undone.'
			);
		await prompt.getByRole('button', { name: 'Confirm' }).click();

		expect(deletePattern).toHaveBeenCalledExactlyOnceWith(1);
		await expect
			.poll(() => navigation.goto.mock.calls)
			.toEqual([['/', { replace: true, invalidate: ['app:summary', 'app:patterns'] }]]);
	});
});
