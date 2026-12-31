import { page, userEvent } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternDetail } from '#lib/api/patterns.js';
import type { ActionMenuItem } from '#lib/components/action-menu.js';
import type { components } from '#lib/api/schema.js';
import { instructionFixture } from '#lib/components/instruction.fixture.js';
import { createEditor, type EditorClient } from '#lib/stores/editor.svelte.js';
import LargeSetDesigns from './LargeSetDesigns.svelte';

vi.mock('$app/navigation', () => ({
	goto: vi.fn(() => Promise.resolve()),
	invalidate: vi.fn(() => Promise.resolve())
}));

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

const PREFERRED = 'PES';
let nextFileId = 1;

function file(name: string): FileOut {
	const format = name.split('.').pop()!.toUpperCase();
	return {
		id: nextFileId++,
		name,
		format,
		kind: 'embroidery',
		companion_ids: [],
		archive_name: null,
		is_preferred: format === PREFERRED,
		is_added: false,
		can_rename: false,
		size_bytes: 12 * 1024,
		download_url: `/api/files/${nextFileId}/download`
	};
}

function design(id: number, name: string, files: FileOut[], flags: Partial<DesignOut> = {}) {
	return {
		id,
		name,
		comment: '',
		pattern_title: '',
		width_mm: 60,
		height_mm: 60,
		stitch_count: 300,
		color_count: 1,
		formats: files.map((entry) => entry.format ?? ''),
		missing_formats: [],
		duplicate_formats: [],
		needs_look: false,
		likely_match_design_id: null,
		instructions: [],
		image_id: null,
		thumb_url: null,
		files,
		...flags
	} satisfies DesignOut;
}

const LETTER_O_ID = 15;
const STRAY_ID = 27;

const letters = [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'].map((letter, index) => {
	const formats = letter === 'O' ? ['exp', 'vp3'] : ['exp', 'pes', 'vp3'];
	return design(
		index + 1,
		`Schul_ABC_${letter}`,
		formats.map((format) => file(`Schul_ABC_${letter}.${format}`)),
		letter === 'O' ? { missing_formats: ['PES'], needs_look: true } : {}
	);
});

const schoolAlphabet: PatternDetail = {
	id: 2,
	title: 'Schulalphabet Applikation',
	status: 'to_review',
	category: null,
	tags: [],
	notes: '',
	cover: null,
	created_at: '2026-12-18T10:00:00Z',
	design_count: 27,
	file_count: 78,
	zip_file_count: 78,
	formats: ['PES', 'EXP', 'VP3'],
	preferred_format: PREFERRED,
	has_preferred_format: true,
	hoop_sizes: [],
	match: null,
	zips: [
		{
			id: 1,
			name: 'Schulalphabet_Applikation.zip',
			size_bytes: 5 * 1024 * 1024,
			other_pattern_count: 0,
			download_url: '/api/patterns/1/originals/1'
		}
	],
	motifs: [],
	designs_by_zip: [],
	asks_to_split: false,
	title_suggestion: {
		value: 'Schulalphabet Applikation',
		source: 'zip_name',
		detail: 'Schulalphabet_Applikation.zip'
	},
	images: [],
	hidden_photos: [],
	designs: [
		...letters,
		design(STRAY_ID, 'ABC_O', [file('ABC_O.pes')], {
			missing_formats: ['EXP', 'VP3'],
			needs_look: true,
			likely_match_design_id: LETTER_O_ID
		})
	],
	instructions: [],
	other_files: [],
	needs_look_count: 2,
	duplicate_matches: [],
	downloads: [],
	ai: null
};

const unusedClient = {} as EditorClient;

async function renderAlphabet(
	fileActions = vi.fn((): ActionMenuItem[] => []),
	editor = createEditor(schoolAlphabet, unusedClient)
) {
	await render(LargeSetDesigns, {
		editor,
		layout: 'chips',
		withFilters: true,
		headingId: (designId: number) => `design-${designId}`,
		duplicateOf: new Map(),
		fileActions
	});
}

const rows = () => page.getByRole('article');
const row = (name: string) => page.getByRole('article', { name, exact: true });

function isBelowNameIn(name: string, chip: Element): boolean {
	const heading = row(name).getByRole('heading').element();
	return chip.getBoundingClientRect().top >= heading.getBoundingClientRect().bottom;
}

describe('LargeSetDesigns', () => {
	it('lists every design of the alphabet in one compact row', async () => {
		await renderAlphabet();

		await expect.element(rows()).toHaveLength(27);
		await expect
			.element(page.getByRole('button', { name: 'All 27' }))
			.toHaveAttribute('aria-pressed', 'true');
		await expect.element(page.getByText('Showing', { exact: false })).not.toBeInTheDocument();
	});

	it('shows only the designs that need a look', async () => {
		await renderAlphabet();

		await page.getByRole('button', { name: 'Needs a look · 2' }).click();

		await expect.element(rows()).toHaveLength(2);
		await expect.element(row('Schul_ABC_O')).toBeVisible();
		await expect.element(row('ABC_O')).toBeVisible();
		await expect.element(page.getByText('Showing 2 of 27 designs')).toBeVisible();
	});

	it('filters by name without regard to case', async () => {
		await renderAlphabet();

		await page.getByRole('searchbox', { name: 'Filter designs' }).fill('Q');

		await expect.element(rows()).toHaveLength(1);
		await expect.element(row('Schul_ABC_Q')).toBeVisible();
		await expect.element(page.getByText('Showing 1 of 27 designs')).toBeVisible();

		await page.getByRole('searchbox', { name: 'Filter designs' }).fill('abc_o');
		await expect.element(rows()).toHaveLength(2);
	});

	it('marks the format a design lacks and the design with a single stray format', async () => {
		await renderAlphabet();

		const letterO = row('Schul_ABC_O');
		await expect.element(letterO.getByRole('img', { name: 'PES missing' })).toBeVisible();
		await expect.element(letterO.getByText('PES missing', { exact: true })).toBeVisible();

		const stray = row('ABC_O');
		await expect.element(stray.getByText('Only PES')).toBeVisible();
		await expect
			.element(stray.getByRole('button', { name: 'PES, needs a look: ABC_O.pes' }))
			.toBeVisible();
	});

	it('names the stray design and its likely match in the banner', async () => {
		await renderAlphabet();

		await expect
			.element(
				page.getByText(
					'2 designs need a look: “ABC_O” has only a PES file, and Schul_ABC_O has none. The file probably belongs to Schul_ABC_O.'
				)
			)
			.toBeVisible();

		await page.getByRole('button', { name: 'Show them' }).click();
		await expect.element(rows()).toHaveLength(2);
	});

	it('opens the actions of a file from its chip', async () => {
		const moveToDesign = vi.fn();
		await renderAlphabet(
			vi.fn((): ActionMenuItem[] => [{ label: 'Move to design…', onselect: moveToDesign }])
		);

		const chip = row('ABC_O').getByRole('button', { name: 'PES, needs a look: ABC_O.pes' });
		await chip.click();
		await expect.element(chip).toHaveAttribute('aria-expanded', 'true');
		await page.getByRole('menuitem', { name: 'Move to design…' }).click();

		expect(moveToDesign).toHaveBeenCalledOnce();
	});

	it('renames a design when she clicks its name', async () => {
		await renderAlphabet();

		await row('Schul_ABC_A').getByRole('button', { name: 'Schul_ABC_A' }).click();
		const input = page.getByRole('textbox', { name: 'Rename design' });
		await expect.element(input).toHaveFocus();
		await userEvent.keyboard('Letter A{Enter}');

		await expect.element(row('Letter A')).toBeVisible();
	});

	it('gives focus back to the name once she renamed it by keyboard', async () => {
		await renderAlphabet();

		await row('Schul_ABC_A').getByRole('button', { name: 'Schul_ABC_A' }).click();
		await userEvent.keyboard('{Escape}');

		await expect
			.element(row('Schul_ABC_A').getByRole('button', { name: 'Schul_ABC_A' }))
			.toHaveFocus();
	});

	it('points a doubled format to the files it opens only while they are shown', async () => {
		const [first, ...rest] = schoolAlphabet.designs;
		const doubled = {
			...first,
			files: [...first.files, file('Schul_ABC_A_copy.pes')],
			duplicate_formats: ['PES']
		};
		await renderAlphabet(
			undefined,
			createEditor({ ...schoolAlphabet, designs: [doubled, ...rest] }, unusedClient)
		);

		const chip = row('Schul_ABC_A').getByRole('button', { name: /PES/ });
		await expect.element(chip).not.toHaveAttribute('aria-controls');
		await chip.click();

		const controlled = chip.element().getAttribute('aria-controls') ?? '';
		expect(document.getElementById(controlled)?.textContent).toContain('Schul_ABC_A_copy.pes');
	});

	it('keeps the design she renames in the filtered list until she is done', async () => {
		const renamed = (name: string): PatternDetail => ({
			...schoolAlphabet,
			designs: schoolAlphabet.designs.map((entry) =>
				entry.name === 'Schul_ABC_Q' ? { ...entry, name } : entry
			)
		});
		const updateDesign = vi.fn((_: number, body: { name?: string }) =>
			Promise.resolve(renamed(body.name ?? ''))
		);
		const editor = createEditor(schoolAlphabet, { updateDesign } as unknown as EditorClient);
		await renderAlphabet(undefined, editor);

		await page.getByRole('searchbox', { name: 'Filter designs' }).fill('Q');
		await row('Schul_ABC_Q').getByRole('button', { name: 'Schul_ABC_Q' }).click();
		await userEvent.keyboard('L');

		const input = page.getByRole('textbox', { name: 'Rename design' });
		await expect.element(input).toHaveValue('L');
		await userEvent.keyboard('etter Q{Enter}');

		await expect.element(row('Letter Q')).toBeVisible();
		expect(updateDesign).toHaveBeenLastCalledWith(17, { name: 'Letter Q' });
		expect(updateDesign).not.toHaveBeenCalledWith(17, { name: 'L' });
	});

	it('does not filter for designs that need a look again once none are left', async () => {
		const editor = createEditor(schoolAlphabet, unusedClient);
		await renderAlphabet(undefined, editor);
		await page.getByRole('button', { name: 'Needs a look · 2' }).click();
		await expect.element(rows()).toHaveLength(2);

		const fixed = { ...schoolAlphabet, needs_look_count: 0 };
		editor.pattern = {
			...fixed,
			designs: fixed.designs.map((entry) => ({ ...entry, needs_look: false }))
		};
		await expect.element(rows()).toHaveLength(27);

		editor.pattern = schoolAlphabet;
		await expect.element(rows()).toHaveLength(27);
		await expect
			.element(page.getByRole('button', { name: 'All 27' }))
			.toHaveAttribute('aria-pressed', 'true');
	});

	it('adds a comment to a design from its menu', async () => {
		const updateDesign = vi.fn(() => Promise.resolve(schoolAlphabet));
		const editor = createEditor(schoolAlphabet, { updateDesign } as unknown as EditorClient);
		await renderAlphabet(undefined, editor);

		await page.getByRole('button', { name: 'Actions for Schul_ABC_A' }).click();
		await page.getByRole('menuitem', { name: 'Add comment' }).click();
		const field = page.getByRole('textbox', { name: 'Comment' });
		await expect.element(field).toHaveFocus();
		await userEvent.keyboard('Tear-away');
		await page.getByRole('button', { name: 'Done' }).click();

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		await vi.waitFor(() =>
			expect(updateDesign).toHaveBeenCalledExactlyOnceWith(1, { comment: 'Tear-away' })
		);
	});

	it('takes the comment back when she cancels', async () => {
		const updateDesign = vi.fn(() => Promise.resolve(schoolAlphabet));
		const editor = createEditor(schoolAlphabet, { updateDesign } as unknown as EditorClient);
		await renderAlphabet(undefined, editor);

		await page.getByRole('button', { name: 'Actions for Schul_ABC_A' }).click();
		await page.getByRole('menuitem', { name: 'Add comment' }).click();
		await userEvent.keyboard('Tear-away');
		await page.getByRole('button', { name: 'Cancel' }).click();

		expect(editor.designComment(1)).toBe('');
		expect(editor.hasUnsavedChanges).toBe(false);
	});

	it('keeps up to three chips beside the name', async () => {
		await renderAlphabet();

		const chip = row('Schul_ABC_A').getByRole('button', { name: /^PES/ });
		expect(isBelowNameIn('Schul_ABC_A', chip.element())).toBe(false);
	});

	it('puts the chips of every row below the names once one design has more than three', async () => {
		const [first, ...rest] = schoolAlphabet.designs;
		const withInstruction = {
			...first,
			instructions: [instructionFixture(901, 'Schul_ABC_A.pdf')]
		};
		const editor = createEditor(
			{ ...schoolAlphabet, designs: [withInstruction, ...rest] },
			unusedClient
		);
		await renderAlphabet(undefined, editor);

		const instruction = row('Schul_ABC_A').getByRole('button', {
			name: 'Instructions, PDF: Schul_ABC_A.pdf'
		});
		expect(isBelowNameIn('Schul_ABC_A', instruction.element())).toBe(true);
		const otherChip = row('Schul_ABC_B').getByRole('button', { name: /^PES/ });
		expect(isBelowNameIn('Schul_ABC_B', otherChip.element())).toBe(true);
	});
});
