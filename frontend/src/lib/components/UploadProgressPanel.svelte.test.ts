import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import UploadProgressPanel from './UploadProgressPanel.svelte';
import { duplicateZipRows } from './upload-steps.js';

type JobOut = components['schemas']['JobOut'];

const MB = 1024 * 1024;

const drawingPreviews: JobOut = {
	id: 'job-1',
	kind: 'ingest',
	state: 'running',
	filename: 'Herbstblaetter_2026.zip',
	size_bytes: 6.8 * MB,
	steps: [
		{ key: 'uploading', state: 'done', detail: {} },
		{ key: 'unpacking', state: 'done', detail: { file_count: 27 } },
		{ key: 'checking_duplicates', state: 'done', detail: { matching_file_count: 0 } },
		{ key: 'drawing_previews', state: 'active', detail: { done: 4, total: 6 } }
	],
	pattern_id: 1,
	result: null,
	error: null
};

function renderPanel(props: Partial<Parameters<typeof UploadProgressPanel>[1]> = {}) {
	return render(UploadProgressPanel, {
		filename: 'Herbstblaetter_2026.zip',
		job: drawingPreviews,
		sentBytes: 6.8 * MB,
		totalBytes: 6.8 * MB,
		secondsLeft: null,
		...props
	});
}

describe('UploadProgressPanel', () => {
	it('shows the steps of a running job without the duplicate check', async () => {
		const { container } = await renderPanel();

		await expect.element(page.getByText('4 of 6 designs')).toBeVisible();
		await expect.element(page.getByText('27 files found')).toBeVisible();
		expect(container.querySelectorAll('[data-state="done"]')).toHaveLength(2);
		expect(container.querySelectorAll('[data-state="active"]')).toHaveLength(1);
		await expect.element(page.getByText('Checking for duplicates')).not.toBeInTheDocument();
		await expect.element(page.getByText('You can keep browsing.')).toBeVisible();
		await expect.element(page.getByRole('status')).toBeInTheDocument();
	});

	it('shows the size and the time left while the file is sent', async () => {
		await renderPanel({ job: null, sentBytes: 2 * MB, totalBytes: 6.8 * MB, secondsLeft: 3 });

		const uploading = page.getByRole('listitem').filter({ hasText: 'Uploading' });
		await expect.element(uploading.getByText('6.8 MB · about 3 seconds left')).toBeVisible();
		await expect.element(page.getByText('Waiting').first()).toBeVisible();
		await expect.element(page.getByText('Getting AI suggestions')).not.toBeInTheDocument();
	});

	it('shows the AI step only when the job has it', async () => {
		await renderPanel({
			job: {
				...drawingPreviews,
				steps: [...drawingPreviews.steps, { key: 'ai_suggestions', state: 'pending', detail: {} }]
			}
		});

		await expect.element(page.getByText('Getting AI suggestions')).toBeVisible();
	});

	it('can hide its steps', async () => {
		await renderPanel();

		await page.getByRole('button', { name: 'Hide steps' }).click();

		await expect.element(page.getByText('4 of 6 designs')).not.toBeInTheDocument();
		await expect
			.element(page.getByRole('button', { name: 'Show steps' }))
			.toHaveAttribute('aria-expanded', 'false');
	});

	it('shows the duplicate check of a refused ZIP as the phone draws it', async () => {
		await renderPanel({
			job: null,
			steps: duplicateZipRows(6.8 * MB),
			summary: '6.8 MB · checked against your library',
			note: 'You can leave this screen.',
			collapsible: false
		});

		const check = page.getByRole('listitem').filter({ hasText: 'Checking for duplicates' });
		await expect.element(check.getByText('Same ZIP found')).toBeVisible();
		await expect.element(page.getByText('6.8 MB · checked against your library')).toBeVisible();
		await expect.element(page.getByText('You can leave this screen.')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Hide steps' })).not.toBeInTheDocument();
	});
});
