import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { PatternUpdate } from '#lib/api/editing.js';
import type { PatternDetail } from '#lib/api/patterns.js';
import type { components } from '#lib/api/schema.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import Page from './+page.svelte';
import { load } from './+page';

const autumnLeaves: PatternDetail = {
	id: 1,
	title: 'Autumn Leaves Set',
	status: 'saved',
	category: null,
	tags: [],
	notes: '',
	cover: null,
	created_at: '2026-12-18T10:00:00Z',
	design_count: 0,
	file_count: 0,
	zip_file_count: 0,
	formats: [],
	preferred_format: 'EXP',
	has_preferred_format: false,
	hoop_sizes: [],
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
	designs: [],
	instructions: [],
	other_files: [],
	needs_look_count: 0,
	duplicate_matches: [],
	downloads: [],
	ai: null
};

const herbstBasics = {
	pattern: { id: 2, title: 'Herbst Basics' },
	files: [{ file_id: 7, design_id: null, design_name: null, format: 'EXP' }]
} as unknown as components['schemas']['DuplicateMatch'];

const goto = vi.hoisted(() => vi.fn(() => Promise.resolve()));
const invalidate = vi.hoisted(() => vi.fn(() => Promise.resolve()));
const appPage: { state: App.PageState } = vi.hoisted(() => ({ state: {} }));
const updatePattern = vi.hoisted(() =>
	vi.fn((_: number, body: PatternUpdate) => Promise.resolve(body))
);
const patternDetail = vi.hoisted(() => ({ current: null as PatternDetail | null }));

vi.mock('$app/navigation', () => ({
	goto,
	invalidate,
	beforeNavigate: vi.fn(),
	afterNavigate: vi.fn()
}));

vi.mock('$app/state', () => ({ page: appPage }));

vi.mock('#lib/api/editing.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api/editing.js')>()),
	updatePattern: (patternId: number, body: PatternUpdate) =>
		updatePattern(patternId, body).then((change) => ({ ...autumnLeaves, ...change })),
	suggestTags: () => Promise.resolve([]),
	listCategories: () => Promise.resolve([])
}));

vi.mock('#lib/api/suggestions.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api/suggestions.js')>()),
	listActiveJobs: () => Promise.resolve([])
}));

vi.mock('#lib/api/settings.js', () => ({
	getSettings: () => Promise.reject(new Error('offline'))
}));

vi.mock('#lib/api/patterns.js', () => ({
	getPatternDetail: () => Promise.resolve(patternDetail.current)
}));

function pageData(pattern: PatternDetail, aiEnabled = false) {
	return {
		data: { pattern, categories: [], aiEnabled },
		params: { id: String(pattern.id) }
	} as never;
}

const AI_FAILED =
	'Your AI service could not make suggestions this time. Everything else works as usual.';

describe('edit page', () => {
	beforeEach(async () => {
		vi.clearAllMocks();
		appPage.state = {};
		updatePattern.mockImplementation((_: number, body: PatternUpdate) => Promise.resolve(body));
		setLocale('en');
		await page.viewport(1280, 900);
	});

	it('has one way back to the pattern and none of the upload decisions', async () => {
		await render(Page, pageData({ ...autumnLeaves, duplicate_matches: [herbstBasics] }));

		await expect
			.element(page.getByRole('heading', { level: 1, name: 'Edit pattern' }))
			.toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Done' })).toBeVisible();
		for (const name of ['Discard upload', 'Finish later', 'Save to library', 'Save anyway']) {
			await expect.element(page.getByRole('button', { name })).not.toBeInTheDocument();
		}
		await expect.element(page.getByText('marked To review')).not.toBeInTheDocument();
		await expect.element(page.getByText('Herbst Basics')).not.toBeInTheDocument();
	});

	it('says the AI service failed only while AI is on', async () => {
		const failed: PatternDetail = {
			...autumnLeaves,
			ai: { status: 'failed', error_code: 'unreachable', title: null, category: null, tags: [] }
		};
		const { unmount } = await render(Page, pageData(failed));

		await expect.element(page.getByRole('textbox', { name: 'Title' })).toBeVisible();
		await expect.element(page.getByText(AI_FAILED)).not.toBeInTheDocument();
		await unmount();

		await render(Page, pageData(failed, true));

		await expect.element(page.getByText(AI_FAILED)).toBeVisible();
	});

	it('keeps the suggestions still pending when asking again failed', async () => {
		await render(
			Page,
			pageData(
				{
					...autumnLeaves,
					ai: {
						status: 'ready',
						error_code: 'timeout',
						title: null,
						category: null,
						tags: [{ value: 'leaf', state: 'pending' }]
					}
				},
				true
			)
		);

		await expect.element(page.getByText(AI_FAILED)).toBeVisible();
		await expect
			.element(page.getByRole('button', { name: 'Add the suggested tag leaf' }))
			.toBeVisible();
	});

	it('does not say where the title was suggested from', async () => {
		await render(Page, pageData(autumnLeaves));

		await expect.element(page.getByRole('textbox', { name: 'Title' })).toBeVisible();
		await expect
			.element(page.getByText('Cleaned up from “Herbstblaetter_2026.zip”'))
			.not.toBeInTheDocument();
	});

	it('stores the last change before it returns to the pattern', async () => {
		await render(Page, pageData(autumnLeaves));

		await page.getByRole('textbox', { name: 'Title' }).fill('Autumn Leaves');
		await page.getByRole('button', { name: 'Done' }).click();

		await expect
			.poll(() => goto.mock.calls)
			.toEqual([['/patterns/1', { replace: true, invalidate: ['app:summary'] }]]);
		expect(updatePattern.mock.calls).toEqual([[1, { title: 'Autumn Leaves' }]]);
	});

	it('goes back to the pattern page when it is the page behind', async () => {
		appPage.state = { patternBehind: true };
		const back = vi.spyOn(history, 'back').mockImplementation(() => undefined);
		await render(Page, pageData(autumnLeaves));

		await page.getByRole('button', { name: 'Done' }).click();

		await expect.poll(() => back.mock.calls.length).toBe(1);
		expect(invalidate.mock.calls).toEqual([['app:summary', true]]);
		expect(goto).not.toHaveBeenCalled();
		back.mockRestore();
	});

	it('stays when the last change could not be stored', async () => {
		updatePattern.mockRejectedValue(new Error('offline'));
		await render(Page, pageData(autumnLeaves));

		await page.getByRole('textbox', { name: 'Title' }).fill('Autumn Leaves');
		await page.getByRole('button', { name: 'Done' }).click();

		await expect.poll(() => updatePattern.mock.calls.length).toBeGreaterThan(0);
		await expect.element(page.getByRole('button', { name: 'Done' })).toBeEnabled();
		expect(goto).not.toHaveBeenCalled();
	});

	it('lets her tap "Done" again when leaving the page failed', async () => {
		goto.mockRejectedValueOnce(new Error('navigation aborted'));
		await render(Page, pageData(autumnLeaves));

		await page.getByRole('button', { name: 'Done' }).click();

		await expect.poll(() => goto.mock.calls.length).toBe(1);
		await expect.element(page.getByRole('button', { name: 'Done' })).toBeEnabled();
	});

	it('offers only "Done" on the phone for a pattern that can’t be split', async () => {
		await page.viewport(390, 844);
		await render(Page, pageData(autumnLeaves));

		await expect.element(page.getByRole('button', { name: 'Done' })).toBeVisible();
		await expect
			.element(page.getByRole('button', { name: 'More actions' }))
			.not.toBeInTheDocument();
		await expect
			.element(page.getByRole('link', { name: 'Back' }))
			.toHaveAttribute('href', '/patterns/1');
	});

	it('leaves by the phone back link the way "Done" does', async () => {
		await page.viewport(390, 844);
		await render(Page, pageData(autumnLeaves));

		await page.getByRole('textbox', { name: 'Title' }).fill('Autumn Leaves');
		await page.getByRole('link', { name: 'Back' }).click();

		await expect
			.poll(() => goto.mock.calls)
			.toEqual([['/patterns/1', { replace: true, invalidate: ['app:summary'] }]]);
		expect(updatePattern.mock.calls).toEqual([[1, { title: 'Autumn Leaves' }]]);
	});

	it('sends a pattern still to review to its review', async () => {
		patternDetail.current = { ...autumnLeaves, status: 'to_review' };

		await expect(
			load({ params: { id: '1' }, fetch } as unknown as Parameters<typeof load>[0])
		).rejects.toMatchObject({ status: 307, location: '/patterns/1/review' });
	});
});
