import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternUpdate } from '#lib/api/editing.js';
import type { PatternDetail } from '#lib/api/patterns.js';
import type { components } from '#lib/api/schema.js';
import Page from './+page.svelte';
import { load } from './+page';

const autumnLeaves: PatternDetail = {
	id: 1,
	title: 'Autumn Leaves Set',
	status: 'to_review',
	category: null,
	tags: ['towel'],
	notes: '',
	cover: null,
	created_at: '2026-12-18T10:00:00Z',
	design_count: 0,
	file_count: 0,
	formats: [],
	preferred_format: 'EXP',
	has_preferred_format: false,
	hoop_sizes: [],
	match: null,
	zip_name: 'Herbstblaetter_2026.zip',
	title_suggestion: {
		value: 'Autumn Leaves Set',
		source: 'zip_name',
		detail: 'Herbstblaetter_2026.zip'
	},
	images: [],
	designs: [],
	instructions: [],
	other_files: [],
	needs_look_count: 0,
	duplicate_matches: [],
	downloads: [],
	ai: null
};

type FileOut = components['schemas']['FileOut'];

const oakFile: FileOut = {
	id: 11,
	name: 'HB_eiche_100.exp',
	format: 'EXP',
	kind: 'embroidery',
	is_preferred: true,
	size_bytes: 42 * 1024,
	download_url: '/api/files/11/download'
};

const withOakLeaf: PatternDetail = {
	...autumnLeaves,
	design_count: 1,
	file_count: 1,
	designs: [
		{
			id: 1,
			name: 'Oak leaf 10x10',
			comment: '',
			width_mm: 94,
			height_mm: 98,
			stitch_count: 11204,
			color_count: 4,
			formats: ['EXP'],
			missing_formats: [],
			duplicate_formats: [],
			needs_look: false,
			likely_match_design_id: null,
			image_id: null,
			thumb_url: null,
			files: [oakFile]
		}
	]
};

const largeOakFile: FileOut = { ...oakFile, id: 12, name: 'HB_eiche_130.exp' };

const withTwoOakLeaves: PatternDetail = {
	...withOakLeaf,
	design_count: 2,
	file_count: 2,
	designs: [
		withOakLeaf.designs[0],
		{ ...withOakLeaf.designs[0], id: 2, name: 'Oak leaf 13x18', files: [largeOakFile] }
	]
};

const afterMoveToLargeOak: PatternDetail = {
	...withTwoOakLeaves,
	design_count: 1,
	designs: [{ ...withTwoOakLeaves.designs[1], files: [oakFile, largeOakFile] }]
};

const fileClient = vi.hoisted(() => ({
	deleteFile: vi.fn(),
	moveFile: vi.fn()
}));

const updatePattern = vi.hoisted(() =>
	vi.fn((_: number, body: PatternUpdate) => Promise.resolve(body))
);

vi.mock('#lib/api/editing.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api/editing.js')>()),
	updatePattern: (patternId: number, body: PatternUpdate) =>
		updatePattern(patternId, body).then((change) => ({ ...autumnLeaves, ...change })),
	suggestTags: () => Promise.resolve([]),
	deleteFile: fileClient.deleteFile,
	moveFile: fileClient.moveFile,
	listCategories: () => Promise.reject(new Error('offline'))
}));

vi.mock('#lib/api/patterns.js', () => ({
	getPatternDetail: () => Promise.resolve(autumnLeaves)
}));

function pageData(pattern: PatternDetail) {
	return { data: { pattern, categories: [] }, params: { id: String(pattern.id) } } as never;
}

async function openFileMenu() {
	await page.getByRole('button', { name: 'Actions for HB_eiche_100.exp' }).click();
}

describe('review page', () => {
	beforeEach(async () => {
		vi.clearAllMocks();
		await page.viewport(1280, 900);
	});

	it('says where the title was suggested from', async () => {
		await render(Page, pageData(autumnLeaves));

		await expect.element(page.getByText('Cleaned up from “Herbstblaetter_2026.zip”')).toBeVisible();
	});

	it('keeps her edits when the layout data loads again', async () => {
		const screen = await render(Page, pageData(autumnLeaves));
		const title = page.getByRole('textbox', { name: 'Title' });

		await title.fill('Autumn Leaves Set, large hoop');
		await screen.rerender(pageData({ ...autumnLeaves }));

		await expect.element(title).toHaveValue('Autumn Leaves Set, large hoop');
		await expect
			.poll(() => updatePattern.mock.calls)
			.toEqual([[1, { title: 'Autumn Leaves Set, large hoop' }]]);

		await screen.rerender(pageData({ ...autumnLeaves }));
		await expect.element(title).toHaveValue('Autumn Leaves Set, large hoop');
	});

	it('takes the category off the pattern', async () => {
		await render(Page, pageData({ ...autumnLeaves, category: { id: 4, name: 'Seasons' } }));

		await page.getByRole('combobox', { name: 'Category' }).click();
		await page.getByRole('option', { name: 'No category' }).click();

		await expect.poll(() => updatePattern.mock.calls).toEqual([[1, { category_id: null }]]);
		await expect.element(page.getByRole('combobox', { name: 'Category' })).toHaveValue('');
	});

	it('stores what she typed when the phone puts the page in the background', async () => {
		await render(Page, pageData(autumnLeaves));
		await page.getByRole('textbox', { name: 'Notes (your own instructions)' }).fill('Tear-away');

		Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true });
		try {
			document.dispatchEvent(new Event('visibilitychange'));
			await new Promise((resolve) => setTimeout(resolve, 50));
		} finally {
			delete (document as { visibilityState?: unknown }).visibilityState;
		}

		expect(updatePattern.mock.calls).toEqual([[1, { notes: 'Tear-away' }]]);
	});

	it('asks before it deletes a file', async () => {
		fileClient.deleteFile.mockResolvedValue({ ...withOakLeaf, designs: [], design_count: 0 });
		await render(Page, pageData(withOakLeaf));

		await openFileMenu();
		await page.getByRole('menuitem', { name: 'Delete file' }).click();
		const prompt = page.getByRole('dialog', { name: 'Delete “HB_eiche_100.exp”?' });
		await expect.element(prompt).toBeVisible();
		await expect
			.element(prompt)
			.toHaveAccessibleDescription(
				'The file is removed from this pattern. The original ZIP keeps a copy.'
			);
		expect(fileClient.deleteFile).not.toHaveBeenCalled();

		await prompt.getByRole('button', { name: 'Delete file' }).click();

		await expect.element(prompt).not.toBeInTheDocument();
		expect(fileClient.deleteFile).toHaveBeenCalledExactlyOnceWith(11);
	});

	it('moves focus to the other files after a move there', async () => {
		fileClient.moveFile.mockResolvedValue({
			...withOakLeaf,
			designs: [{ ...withOakLeaf.designs[0], files: [] }],
			other_files: [oakFile]
		});
		await render(Page, pageData(withOakLeaf));

		await openFileMenu();
		await page.getByRole('menuitem', { name: 'Move to other files' }).click();

		await expect.element(page.getByRole('heading', { name: 'Other files' })).toHaveFocus();
		expect(fileClient.moveFile).toHaveBeenCalledExactlyOnceWith(11, null);
	});

	it('moves a file into the design she picks', async () => {
		fileClient.moveFile.mockResolvedValue(afterMoveToLargeOak);
		await render(Page, pageData(withTwoOakLeaves));

		await openFileMenu();
		await page.getByRole('menuitem', { name: 'Move to design…' }).click();
		const picker = page.getByRole('dialog', { name: 'Move “HB_eiche_100.exp” to…' });
		await expect.element(picker.getByRole('combobox', { name: 'Filter designs' })).toHaveFocus();
		await expect
			.element(picker.getByRole('option', { name: /Oak leaf 10x10/ }))
			.toHaveAttribute('aria-disabled', 'true');
		await expect.element(picker.getByText('current design, removed once empty')).toBeVisible();

		await picker.getByRole('option', { name: /Oak leaf 13x18/ }).click();

		await expect.element(picker).not.toBeInTheDocument();
		expect(fileClient.moveFile).toHaveBeenCalledExactlyOnceWith(11, 2);
		await expect.element(page.getByRole('heading', { name: 'Oak leaf 13x18' })).toHaveFocus();
	});

	it('moves a file through the sheets on the phone', async () => {
		await page.viewport(390, 844);
		fileClient.moveFile.mockResolvedValue(afterMoveToLargeOak);
		await render(Page, pageData(withTwoOakLeaves));

		await page.getByRole('button', { name: /Oak leaf 10x10/, expanded: false }).click();
		await openFileMenu();
		const fileSheet = page.getByRole('dialog', { name: 'HB_eiche_100.exp' });
		await expect.element(fileSheet).toHaveAccessibleDescription('In “Oak leaf 10x10” · 42 KB');
		await fileSheet.getByRole('button', { name: 'Move to design…' }).click();

		const moveSheet = page.getByRole('dialog', { name: 'Move to design' });
		await moveSheet.getByRole('option', { name: /Oak leaf 13x18/ }).click();
		await moveSheet.getByRole('button', { name: 'Move to Oak leaf 13x18' }).click();

		await expect.element(moveSheet).not.toBeInTheDocument();
		expect(fileClient.moveFile).toHaveBeenCalledExactlyOnceWith(11, 2);
	});

	it('still opens the review when the categories cannot be loaded', async () => {
		const data = await load({ params: { id: '1' }, fetch } as unknown as Parameters<
			typeof load
		>[0]);

		expect(data).toEqual({ pattern: autumnLeaves, categories: [] });
	});
});
