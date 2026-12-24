import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import UploadReadyPanel from './UploadReadyPanel.svelte';
import { uploadStepRows } from './upload-steps.js';

const MB = 1024 * 1024;

const stepsAwaitingSuggestions = uploadStepRows(
	{
		id: 'job-1',
		kind: 'ingest',
		state: 'running',
		filename: 'Herbstblaetter_2026.zip',
		size_bytes: 3.1 * MB,
		steps: [
			{ key: 'uploading', state: 'done', detail: {} },
			{ key: 'unpacking', state: 'done', detail: { file_count: 27 } },
			{ key: 'ai_suggestions', state: 'active', detail: {} }
		],
		pattern_id: 1,
		result: null,
		error: null
	},
	{ sentBytes: 3.1 * MB, totalBytes: 3.1 * MB, secondsLeft: null }
);

const readyPattern = {
	title: 'Autumn Leaves Set',
	designCount: 6,
	formatCount: 4,
	reviewHref: '/patterns/1/review',
	onlater: () => undefined
};

describe('UploadReadyPanel', () => {
	it('says nothing about AI suggestions when none are on their way', async () => {
		await render(UploadReadyPanel, readyPattern);

		await expect.element(page.getByText('Ready to review')).toBeVisible();
		await expect.element(page.getByText('Getting AI suggestions…')).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: 'Show steps' })).not.toBeInTheDocument();
	});

	it('offers the review while AI suggestions are on their way and shows the steps on request', async () => {
		await render(UploadReadyPanel, { ...readyPattern, stepsAwaitingSuggestions });

		await expect.element(page.getByRole('link', { name: 'Review now' })).toBeVisible();
		await expect.element(page.getByText('Getting AI suggestions…')).toBeVisible();
		await expect.element(page.getByRole('listitem')).not.toBeInTheDocument();

		await page.getByRole('button', { name: 'Show steps' }).click();

		const suggestions = page.getByRole('listitem').filter({ hasText: 'Getting AI suggestions' });
		await expect.element(suggestions.getByText('In progress')).toBeVisible();
		await expect.element(page.getByText('27 files found')).toBeVisible();

		await page.getByRole('button', { name: 'Hide steps' }).click();

		await expect.element(page.getByRole('listitem')).not.toBeInTheDocument();
	});
});
