import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternDetail } from '#lib/api/patterns.js';
import type { components } from '#lib/api/schema.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import Page from './+page.svelte';

vi.mock('$app/navigation', () => ({
	goto: vi.fn(() => Promise.resolve()),
	invalidate: vi.fn(() => Promise.resolve()),
	snapshot: vi.fn()
}));
vi.mock('#lib/features/detail/back-to-library.svelte.js', () => ({
	backToLibrary: () => () => undefined
}));

type DesignOut = components['schemas']['DesignOut'];

function letter(index: number): DesignOut {
	const name = `ABC_${String.fromCharCode(65 + index)}`;
	return {
		id: index + 1,
		name,
		comment: '',
		pattern_title: '',
		width_mm: 50,
		height_mm: 60,
		stitch_count: 3000,
		color_count: 1,
		formats: ['EXP'],
		missing_formats: [],
		duplicate_formats: [],
		needs_look: false,
		likely_match_design_id: null,
		instructions: [],
		image_id: null,
		thumb_url: null,
		files: [
			{
				id: index + 100,
				name: `${name}.exp`,
				format: 'EXP',
				kind: 'embroidery',
				companion_ids: [],
				archive_name: null,
				is_preferred: true,
				is_added: false,
				can_rename: false,
				size_bytes: 4096,
				download_url: `/api/files/${index + 100}/download`
			}
		]
	};
}

const LETTERS = 14;

const alphabet: PatternDetail = {
	id: 3,
	title: 'School Alphabet',
	status: 'saved',
	category: null,
	tags: [],
	notes: 'Satin stitch',
	cover: null,
	created_at: '2026-12-18T10:00:00Z',
	design_count: LETTERS,
	file_count: LETTERS,
	zip_file_count: LETTERS,
	formats: ['EXP'],
	preferred_format: 'EXP',
	has_preferred_format: true,
	hoop_sizes: [],
	match: null,
	zips: [
		{
			id: 1,
			name: 'Schul_ABC.zip',
			size_bytes: 5 * 1024 * 1024,
			other_pattern_count: 0,
			download_url: '/api/patterns/1/originals/1'
		}
	],
	motifs: [],
	designs_by_zip: [],
	asks_to_split: false,
	title_suggestion: { value: 'School Alphabet', source: 'zip_name', detail: 'Schul_ABC.zip' },
	images: [],
	hidden_photos: [],
	designs: Array.from({ length: LETTERS }, (_, index) => letter(index)),
	instructions: [],
	other_files: [],
	needs_look_count: 0,
	duplicate_matches: [],
	downloads: [{ format: 'EXP', file_count: LETTERS, total_bytes: 57344, is_preferred: true }],
	ai: null
};

const PHONE = { width: 390, height: 844 } as const;
const PHONE_TURNED = { width: 844, height: 390 } as const;

describe('pattern page', () => {
	beforeEach(async () => {
		setLocale('en');
		await page.viewport(PHONE.width, PHONE.height);
	});

	it('keeps the phone tab and the design filter when the screen turns and back', async () => {
		await render(Page, { data: { pattern: alphabet } } as never);
		const filter = page.getByRole('searchbox', { name: 'Filter designs' });
		await filter.fill('ABC_B');

		await page.viewport(PHONE_TURNED.width, PHONE_TURNED.height);
		await expect.element(page.getByRole('tablist')).not.toBeInTheDocument();
		await expect.element(filter).toHaveValue('ABC_B');
		await page.viewport(PHONE.width, PHONE.height);
		await page.getByRole('tab', { name: 'Notes' }).click();
		await page.viewport(PHONE_TURNED.width, PHONE_TURNED.height);
		await expect.element(page.getByRole('tablist')).not.toBeInTheDocument();
		await page.viewport(PHONE.width, PHONE.height);

		await expect
			.element(page.getByRole('tab', { name: 'Notes' }))
			.toHaveAttribute('aria-selected', 'true');
		await page.getByRole('tab', { name: /^Designs/ }).click();
		await expect.element(filter).toHaveValue('ABC_B');
	});
});
