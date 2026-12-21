import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import PatternRow from './PatternRow.svelte';

type PatternSummary = components['schemas']['PatternSummary'];

const mapleNapkin: PatternSummary = {
	id: 5,
	title: 'Maple Napkin Corner',
	status: 'to_review',
	category: { id: 2, name: 'Seasons' },
	tags: ['gift'],
	design_count: 2,
	cover: null,
	formats: ['EXP', 'PES'],
	preferred_format: 'EXP',
	has_preferred_format: true,
	created_at: '2026-12-18T10:00:00Z',
	match: null
};

async function renderRow(pattern: PatternSummary) {
	return render(PatternRow, { pattern });
}

describe('PatternRow', () => {
	beforeEach(async () => {
		await page.viewport(1440, 1024);
	});

	it('shows the category and the design count when the title matched', async () => {
		await renderRow({ ...mapleNapkin, status: 'saved' });

		await expect.element(page.getByText('Maple Napkin Corner')).toBeVisible();
		await expect.element(page.getByText('Seasons · 2 designs')).toBeVisible();
		await expect.element(page.getByText('gift', { exact: true })).toBeVisible();
		await expect.element(page.getByText('EXP', { exact: true })).toBeVisible();
		await expect.element(page.getByText('To review')).not.toBeInTheDocument();
		await expect.element(page.getByRole('link')).toHaveAttribute('href', '/patterns/5');
	});

	it('says that a design name matched', async () => {
		await renderRow({ ...mapleNapkin, match: { field: 'design', text: 'Maple leaf' } });

		await expect.element(page.getByText('Seasons · found in design “Maple leaf”')).toBeVisible();
		await expect.element(page.getByText('To review')).toBeVisible();
		await expect.element(page.getByRole('link')).toHaveAttribute('href', '/patterns/5/review');
	});

	it('says that a tag matched', async () => {
		await renderRow({ ...mapleNapkin, match: { field: 'tag', text: 'leaf' } });

		await expect.element(page.getByText('Seasons · found in tag “leaf”')).toBeVisible();
	});

	it('quotes the PDF around the match', async () => {
		await renderRow({
			...mapleNapkin,
			category: null,
			match: { field: 'pdf', text: '…stitch the oak leaf before the cap…' }
		});

		await expect
			.element(page.getByText('found in PDF: “…stitch the oak leaf before the cap…”'))
			.toBeVisible();
	});

	it('says when the preferred format is missing', async () => {
		await renderRow({ ...mapleNapkin, has_preferred_format: false, formats: ['PES'] });

		await expect.element(page.getByText('No EXP')).toBeVisible();
	});
});
