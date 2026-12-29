import { page } from 'vitest/browser';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { ApiFailure } from '#lib/api/failure.js';
import type { PatternSummary } from '#lib/api/patterns.js';
import MergeDialog from './MergeDialog.svelte';

const mergePatterns = vi.hoisted(() => vi.fn());

vi.mock('#lib/api/sets.js', () => ({ mergePatterns, PATTERN_TITLE_MAX_LENGTH: 200 }));

const meadow: PatternSummary = {
	id: 1,
	title: 'Spring Meadow Border',
	status: 'saved',
	category: { id: 2, name: 'Seasons' },
	tags: [],
	design_count: 4,
	cover: null,
	formats: ['EXP'],
	preferred_format: 'EXP',
	has_preferred_format: true,
	created_at: '2026-12-18T10:00:00Z',
	match: null
};
const acorn: PatternSummary = {
	...meadow,
	id: 2,
	title: 'Little Acorn',
	category: null,
	design_count: 3
};

async function renderDialog() {
	const onclose = vi.fn();
	const onmerged = vi.fn();
	await render(MergeDialog, { patterns: [meadow, acorn], onclose, onmerged });
	return { onclose, onmerged };
}

const title = () => page.getByRole('textbox', { name: 'Title' });
const confirm = () => page.getByRole('button', { name: 'Merge patterns' });

describe('MergeDialog', () => {
	beforeEach(() => mergePatterns.mockResolvedValue({ ...meadow, id: 9 }));

	afterEach(async () => {
		mergePatterns.mockReset();
		await page.viewport(1280, 720);
	});

	it('takes the title of the chosen pattern until someone types another one', async () => {
		await renderDialog();

		await expect.element(title()).toHaveValue('Spring Meadow Border');
		await page.getByText('Little Acorn').click();
		await expect.element(title()).toHaveValue('Little Acorn');

		await title().fill('Spring set');
		await page.getByText('Spring Meadow Border').click();
		await expect.element(title()).toHaveValue('Spring set');
	});

	it('merges into the chosen pattern', async () => {
		const { onmerged } = await renderDialog();

		await page.getByText('Little Acorn').click();
		await confirm().click();

		expect(mergePatterns).toHaveBeenCalledExactlyOnceWith({
			pattern_ids: [1, 2],
			main_pattern_id: 2,
			title: 'Little Acorn'
		});
		await expect.poll(() => onmerged.mock.calls.length).toBe(1);
	});

	it('needs a title', async () => {
		await renderDialog();

		await title().fill(' ');

		await expect.element(confirm()).toBeDisabled();
	});

	it('says in the dialog why the patterns could not be merged', async () => {
		mergePatterns.mockRejectedValue(
			new ApiFailure({ error: { code: 'pattern_not_found', params: {} } }, 404)
		);
		const { onmerged } = await renderDialog();

		await confirm().click();

		await expect
			.element(page.getByRole('alert'))
			.toHaveTextContent('We could not find this pattern.');
		await expect.element(confirm()).toBeEnabled();
		expect(onmerged).not.toHaveBeenCalled();
	});

	it('is a page with a way back on the phone', async () => {
		await page.viewport(390, 844);
		const { onclose } = await renderDialog();
		await expect.element(page.getByText('2 patterns become one set')).toBeVisible();

		await page.getByRole('button', { name: 'Back' }).click();

		expect(onclose).toHaveBeenCalledOnce();
	});
});
