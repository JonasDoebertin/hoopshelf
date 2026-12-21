import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternUpdate } from '#lib/api/editing.js';
import type { PatternDetail } from '#lib/api/patterns.js';
import Page from './+page.svelte';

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
	downloads: []
};

const updatePattern = vi.hoisted(() =>
	vi.fn((_: number, body: PatternUpdate) => Promise.resolve(body))
);

vi.mock('#lib/api/editing.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api/editing.js')>()),
	updatePattern: (patternId: number, body: PatternUpdate) =>
		updatePattern(patternId, body).then((change) => ({ ...autumnLeaves, ...change })),
	suggestTags: () => Promise.resolve([])
}));

function pageData(pattern: PatternDetail) {
	return { data: { pattern, categories: [] }, params: { id: String(pattern.id) } } as never;
}

describe('review page', () => {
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
});
