import { page, userEvent } from 'vitest/browser';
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

type FileOut = components['schemas']['FileOut'];

const oakFile: FileOut = {
	id: 11,
	name: 'HB_eiche_100.exp',
	format: 'EXP',
	kind: 'embroidery',
	companion_ids: [],
	archive_name: null,
	is_preferred: true,
	is_added: false,
	can_rename: false,
	size_bytes: 42 * 1024,
	download_url: '/api/files/11/download'
};

const withOakLeaf: PatternDetail = {
	...autumnLeaves,
	design_count: 1,
	file_count: 1,
	zip_file_count: 1,
	designs: [
		{
			id: 1,
			name: 'Oak leaf 10x10',
			comment: '',
			pattern_title: '',
			width_mm: 94,
			height_mm: 98,
			stitch_count: 11204,
			color_count: 4,
			formats: ['EXP'],
			missing_formats: [],
			duplicate_formats: [],
			needs_look: false,
			likely_match_design_id: null,
			instructions: [],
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
	zip_file_count: 2,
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

const goto = vi.hoisted(() => vi.fn(() => Promise.resolve()));

vi.mock('$app/navigation', () => ({
	goto,
	invalidate: vi.fn(() => Promise.resolve()),
	beforeNavigate: vi.fn(),
	afterNavigate: vi.fn()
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

const suggestionClient = vi.hoisted(() => ({
	setSuggestionState: vi.fn(),
	setTagSuggestionState: vi.fn(),
	dismissTagSuggestions: vi.fn(),
	askForSuggestions: vi.fn(),
	getJob: vi.fn(),
	listActiveJobs: vi.fn(() => Promise.resolve([]))
}));

vi.mock('#lib/api/suggestions.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api/suggestions.js')>()),
	...suggestionClient
}));

vi.mock('#lib/api/settings.js', () => ({
	getSettings: () => Promise.reject(new Error('offline'))
}));

const getPatternDetail = vi.hoisted(() =>
	vi.fn<(fetcher: unknown, patternId: number) => Promise<PatternDetail>>()
);

vi.mock('#lib/api/patterns.js', () => ({ getPatternDetail }));

function pageData(pattern: PatternDetail, aiEnabled = false) {
	return {
		data: { pattern, categories: [], aiEnabled },
		params: { id: String(pattern.id) }
	} as never;
}

const withSuggestions: PatternDetail = {
	...autumnLeaves,
	title: 'Herbstblaetter 2026',
	ai: {
		status: 'ready',
		error_code: null,
		title: { value: 'Autumn Leaves Set', state: 'pending' },
		category: { value: 'Seasons', state: 'pending' },
		tags: [
			{ value: 'leaf', state: 'pending' },
			{ value: 'autumn', state: 'pending' }
		]
	}
};

const AI_BANNER =
	'Your AI service suggested a title, a category and tags. Accept the ones you want.';

async function openFileMenu() {
	await page.getByRole('button', { name: 'Actions for HB_eiche_100.exp' }).click();
}

describe('review page', () => {
	beforeEach(async () => {
		vi.clearAllMocks();
		getPatternDetail.mockImplementation(() => Promise.resolve(autumnLeaves));
		await page.viewport(1280, 900);
	});

	it('lets her save again when leaving the page failed', async () => {
		goto.mockRejectedValueOnce(new Error('navigation aborted'));
		await render(Page, pageData(autumnLeaves));

		await page.getByRole('button', { name: 'Save to library' }).click();

		await expect.poll(() => goto.mock.calls.length).toBe(1);
		await expect.element(page.getByRole('button', { name: 'Save to library' })).toBeEnabled();
	});

	it('lets her finish later again when leaving the page failed', async () => {
		goto.mockRejectedValueOnce(new Error('navigation aborted'));
		await render(Page, pageData(autumnLeaves));

		await page.getByRole('button', { name: 'Finish later' }).click();

		await expect.poll(() => goto.mock.calls.length).toBe(1);
		await expect.element(page.getByRole('button', { name: 'Finish later' })).toBeEnabled();
	});

	it('says where the title was suggested from', async () => {
		await render(Page, pageData(autumnLeaves));

		await expect.element(page.getByText('Cleaned up from “Herbstblaetter_2026.zip”')).toBeVisible();
	});

	it.each([
		['folder_name', 'Autumn_Leaves', 'Cleaned up from the folder “Autumn_Leaves”'],
		['pdf_heading', 'Autumn Leaves', 'Suggested from the PDF heading “Autumn Leaves”']
	] as const)('names the title source %s', async (source, detail, hint) => {
		const title_suggestion = { value: 'Autumn Leaves', source, detail };
		await render(
			Page,
			pageData({ ...autumnLeaves, title: title_suggestion.value, title_suggestion })
		);

		await expect.element(page.getByText(hint)).toBeVisible();
	});

	it('says nothing about the source of a title someone gave the pattern', async () => {
		await render(Page, pageData({ ...autumnLeaves, title: 'Grandma’s leaves' }));

		await expect.element(page.getByRole('textbox', { name: 'Title' })).toBeVisible();
		await expect.element(page.getByText(/^Cleaned up from/)).not.toBeInTheDocument();
	});

	it('names the title source in short on the phone', async () => {
		await page.viewport(390, 844);
		const title_suggestion = { value: 'Leaves', source: 'folder_name', detail: 'Leaves' } as const;
		await render(
			Page,
			pageData({ ...autumnLeaves, title: title_suggestion.value, title_suggestion })
		);

		await expect.element(page.getByText('Cleaned up from the folder name')).toBeVisible();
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

	it('moves focus to the designs heading when the design she picked is not shown', async () => {
		fileClient.moveFile.mockResolvedValue({ ...afterMoveToLargeOak, designs: [] });
		await render(Page, pageData(withTwoOakLeaves));

		await openFileMenu();
		await page.getByRole('menuitem', { name: 'Move to design…' }).click();
		await page
			.getByRole('dialog', { name: 'Move “HB_eiche_100.exp” to…' })
			.getByRole('option', { name: /Oak leaf 13x18/ })
			.click();

		await expect.element(page.getByRole('heading', { name: 'Designs' })).toHaveFocus();
	});

	it('lets no key start another file change while one is stored, and keeps focus', async () => {
		let answer!: (detail: PatternDetail) => void;
		fileClient.moveFile.mockReturnValue(new Promise((done) => (answer = done)));
		await render(Page, pageData(withOakLeaf));

		await openFileMenu();
		await page.getByRole('menuitem', { name: 'Move to other files' }).click();
		const trigger = page.getByRole('button', { name: 'Actions for HB_eiche_100.exp' });
		await expect.element(trigger).toHaveFocus();

		await userEvent.keyboard('{Enter}');
		await expect.element(page.getByRole('menu')).not.toBeInTheDocument();
		await expect.element(trigger).toHaveFocus();

		answer({
			...withOakLeaf,
			designs: [{ ...withOakLeaf.designs[0], files: [] }],
			other_files: [oakFile]
		});
		await expect.element(page.getByRole('heading', { name: 'Other files' })).toHaveFocus();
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

	it('offers the AI suggestions and undoes an accepted title', async () => {
		const accepted: PatternDetail = {
			...withSuggestions,
			title: 'Autumn Leaves Set',
			ai: { ...withSuggestions.ai!, title: { value: 'Autumn Leaves Set', state: 'accepted' } }
		};
		suggestionClient.setSuggestionState
			.mockResolvedValueOnce(accepted)
			.mockResolvedValueOnce(withSuggestions);
		await render(Page, pageData(withSuggestions));
		const title = page.getByRole('textbox', { name: 'Title' });

		await expect.element(page.getByText(AI_BANNER)).toBeVisible();
		await page
			.getByRole('group', { name: 'Suggested Autumn Leaves Set' })
			.getByRole('button', { name: 'Accept' })
			.click();

		await expect.element(title).toHaveValue('Autumn Leaves Set');
		await expect.element(page.getByText('Suggestion accepted ·')).toBeVisible();
		const undo = page.getByRole('button', { name: 'Undo' });
		await expect.element(undo).toHaveFocus();
		await undo.click();

		await expect.element(title).toHaveValue('Herbstblaetter 2026');
		await expect
			.element(
				page
					.getByRole('group', { name: 'Suggested Autumn Leaves Set' })
					.getByRole('button', { name: 'Accept' })
			)
			.toHaveFocus();
		expect(suggestionClient.setSuggestionState.mock.calls).toEqual([
			[1, 'title', 'accepted'],
			[1, 'title', 'pending']
		]);
	});

	it('adds a suggested tag with a click and dismisses the rest', async () => {
		const withLeaf: PatternDetail = {
			...withSuggestions,
			tags: ['towel', 'leaf'],
			ai: {
				...withSuggestions.ai!,
				tags: [
					{ value: 'leaf', state: 'accepted' },
					{ value: 'autumn', state: 'pending' }
				]
			}
		};
		suggestionClient.setTagSuggestionState.mockResolvedValueOnce(withLeaf);
		suggestionClient.dismissTagSuggestions.mockResolvedValueOnce({
			...withLeaf,
			ai: { ...withLeaf.ai!, tags: [withLeaf.ai!.tags[0], { value: 'autumn', state: 'dismissed' }] }
		});
		await render(Page, pageData(withSuggestions));
		const suggested = page.getByRole('group', { name: 'Suggested tags' });

		await suggested.getByRole('button', { name: 'Add the suggested tag leaf' }).click();
		await expect.element(page.getByRole('button', { name: 'Remove leaf' })).toBeVisible();
		await expect
			.element(suggested.getByRole('button', { name: 'Add the suggested tag autumn' }))
			.toHaveFocus();
		await suggested.getByRole('button', { name: 'Dismiss all' }).click();

		await expect.element(suggested).not.toBeInTheDocument();
		await expect.element(page.getByRole('textbox', { name: 'Tags' })).toHaveFocus();
		expect(suggestionClient.setTagSuggestionState).toHaveBeenCalledExactlyOnceWith(
			1,
			'leaf',
			'accepted'
		);
		expect(suggestionClient.dismissTagSuggestions).toHaveBeenCalledExactlyOnceWith(1);
	});

	it('keeps focus on Dismiss all when the suggested tags could not be dismissed', async () => {
		suggestionClient.dismissTagSuggestions.mockRejectedValueOnce(new TypeError('offline'));
		await render(Page, pageData(withSuggestions));
		const dismissAll = page
			.getByRole('group', { name: 'Suggested tags' })
			.getByRole('button', { name: 'Dismiss all' });

		await dismissAll.click();

		await expect.element(dismissAll).toHaveFocus();
	});

	it('moves focus to the field whose suggestion she dismissed', async () => {
		const withoutTitle: PatternDetail = {
			...withSuggestions,
			ai: { ...withSuggestions.ai!, title: { value: 'Autumn Leaves Set', state: 'dismissed' } }
		};
		suggestionClient.setSuggestionState.mockResolvedValueOnce(withoutTitle).mockResolvedValueOnce({
			...withoutTitle,
			ai: { ...withoutTitle.ai!, category: { value: 'Seasons', state: 'dismissed' } }
		});
		await render(Page, pageData(withSuggestions));

		await page
			.getByRole('group', { name: 'Suggested Autumn Leaves Set' })
			.getByRole('button', { name: 'Dismiss' })
			.click();
		await expect.element(page.getByRole('textbox', { name: 'Title' })).toHaveFocus();

		await page
			.getByRole('group', { name: 'Suggested Seasons' })
			.getByRole('button', { name: 'Dismiss' })
			.click();
		await expect.element(page.getByRole('combobox', { name: 'Category' })).toHaveFocus();
	});

	it('leaves focus where she went while the answer was on its way', async () => {
		const accepted: PatternDetail = {
			...withSuggestions,
			title: 'Autumn Leaves Set',
			ai: { ...withSuggestions.ai!, title: { value: 'Autumn Leaves Set', state: 'accepted' } }
		};
		let answer!: (pattern: PatternDetail) => void;
		suggestionClient.setSuggestionState.mockReturnValueOnce(
			new Promise((resolve) => (answer = resolve))
		);
		await render(Page, pageData(withSuggestions));
		const notes = page.getByRole('textbox', { name: 'Notes (your own instructions)' });

		await page
			.getByRole('group', { name: 'Suggested Autumn Leaves Set' })
			.getByRole('button', { name: 'Accept' })
			.click();
		await notes.click();
		answer(accepted);

		await expect.element(page.getByText('Suggestion accepted ·')).toBeVisible();
		await expect.element(notes).toHaveFocus();
	});

	it('moves focus to the tags once she added the last suggested tag', async () => {
		const onlyLeaf: PatternDetail = {
			...withSuggestions,
			ai: { ...withSuggestions.ai!, tags: [{ value: 'leaf', state: 'pending' }] }
		};
		suggestionClient.setTagSuggestionState.mockResolvedValueOnce({
			...onlyLeaf,
			tags: ['towel', 'leaf'],
			ai: { ...onlyLeaf.ai!, tags: [{ value: 'leaf', state: 'accepted' }] }
		});
		await render(Page, pageData(onlyLeaf));

		await page.getByRole('button', { name: 'Add the suggested tag leaf' }).click();

		await expect.element(page.getByRole('textbox', { name: 'Tags' })).toHaveFocus();
	});

	it('offers Undo only for what she accepted on this page', async () => {
		await render(
			Page,
			pageData({
				...withSuggestions,
				ai: {
					...withSuggestions.ai!,
					title: { value: 'Autumn Leaves Set', state: 'accepted' },
					category: { value: 'Seasons', state: 'accepted' }
				}
			})
		);

		await expect.element(page.getByText(AI_BANNER)).toBeVisible();
		await expect.element(page.getByText('Suggestion accepted ·')).not.toBeInTheDocument();
		await expect
			.element(page.getByRole('group', { name: 'Suggested Autumn Leaves Set' }))
			.not.toBeInTheDocument();
	});

	it('announces suggestions that arrive after the page has loaded', async () => {
		let arrive!: (pattern: PatternDetail) => void;
		getPatternDetail.mockReturnValueOnce(new Promise((resolve) => (arrive = resolve)));
		const { container } = await render(Page, pageData(autumnLeaves, true));
		await vi.waitFor(() => expect(getPatternDetail).toHaveBeenCalledOnce());
		const region = container.querySelector('.ai-suggestions');
		expect(region?.getAttribute('role')).toBe('status');
		expect(region?.textContent?.trim()).toBe('');

		arrive(withSuggestions);

		await expect.element(page.getByText(AI_BANNER)).toBeVisible();

		expect(container.querySelector('.ai-suggestions')).toBe(region);
		expect(region?.textContent).toContain(AI_BANNER);
		expect(region?.querySelectorAll('[role]')).toHaveLength(0);
	});

	it('shows only a warning when the AI service failed', async () => {
		await render(
			Page,
			pageData(
				{
					...autumnLeaves,
					ai: { status: 'failed', error_code: 'unreachable', title: null, category: null, tags: [] }
				},
				true
			)
		);

		await expect
			.element(
				page.getByText(
					'Your AI service could not make suggestions this time. Everything else works as usual.'
				)
			)
			.toBeVisible();
		await expect.element(page.getByText(AI_BANNER)).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: 'Ask AI again' })).toBeVisible();
	});

	it('offers to ask the AI service again only while AI is on', async () => {
		await render(Page, pageData(autumnLeaves));

		await expect.element(page.getByRole('heading', { name: 'Details' })).toBeInTheDocument();
		await expect
			.element(page.getByRole('button', { name: 'Ask AI again' }))
			.not.toBeInTheDocument();
	});

	it('shows that suggestions are still coming while the AI service answers', async () => {
		suggestionClient.askForSuggestions.mockResolvedValueOnce({
			id: 'ask',
			kind: 'ai_suggest',
			state: 'queued',
			filename: null,
			size_bytes: null,
			steps: [{ key: 'ai_suggestions', state: 'pending', detail: {} }],
			pattern_id: 1,
			result: null,
			error: null
		});
		suggestionClient.getJob.mockReturnValue(new Promise(() => {}));
		await render(Page, pageData(autumnLeaves, true));

		await page.getByRole('button', { name: 'Ask AI again' }).click();

		await expect
			.element(
				page.getByText(
					'Your AI service is still working on suggestions. You can keep editing meanwhile.'
				)
			)
			.toBeVisible();
		await expect
			.element(page.getByRole('button', { name: 'Ask AI again' }))
			.toHaveAttribute('aria-busy', 'true');
	});

	it('still opens the review when the categories cannot be loaded', async () => {
		const data = await load({ params: { id: '1' }, fetch } as unknown as Parameters<
			typeof load
		>[0]);

		expect(data).toEqual({ pattern: autumnLeaves, categories: [], aiEnabled: false });
	});
});
