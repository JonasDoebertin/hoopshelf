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
		await expect.element(page.getByRole('link')).toHaveAttribute('href', '/patterns/5');
	});

	it('says that a design name matched', async () => {
		await renderRow({ ...mapleNapkin, match: { field: 'design', text: 'Maple leaf' } });

		await expect.element(page.getByText('Seasons · found in design “Maple leaf”')).toBeVisible();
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

	it('gives a match its own line under the category in a narrow row', async () => {
		await page.viewport(390, 844);
		const text =
			'…so use heavy linen and two layers of tear-away stabilizer under the satin edges,…';
		await renderRow({ ...mapleNapkin, match: { field: 'design_comment', text } });

		const row = page.getByRole('link').element();
		const box = (selector: string) => row.querySelector(selector)!.getBoundingClientRect();
		await expect.element(page.getByText('Seasons', { exact: true })).toBeVisible();
		expect(box('.detail').top).toBeGreaterThan(box('.thumb').bottom);
		expect(box('.detail').left).toBe(box('.thumb').left);
		expect(box('.detail').right).toBe(box('.pill').right);
		expect(box('.detail').height).toBeCloseTo(2 * 14 * 1.3, 0);
		expect(box('.category').top).toBeGreaterThan(box('.title').top);
		expect(box('.separator').width).toBe(0);
	});

	it('keeps category and design count on one line in a narrow row without a match', async () => {
		await page.viewport(390, 844);
		await renderRow(mapleNapkin);

		await expect.element(page.getByText('Seasons · 2 designs')).toBeVisible();
	});

	it('says when the preferred format is missing', async () => {
		await renderRow({ ...mapleNapkin, has_preferred_format: false, formats: ['PES'] });

		await expect.element(page.getByText('No EXP')).toBeVisible();
		await expect.element(page.getByText('PES', { exact: true })).toBeVisible();
	});

	it('starts the tags at the same place whatever the format column says', async () => {
		const start = async (pattern: PatternSummary) =>
			(await renderRow(pattern)).container.querySelector('.tags')!.getBoundingClientRect().left;

		expect(await start({ ...mapleNapkin, has_preferred_format: false })).toBe(
			await start(mapleNapkin)
		);
	});

	it('counts the tags that do not fit instead of cutting them off', async () => {
		await page.viewport(1000, 800);
		const tags = [
			'table runner',
			'christmas',
			'kitchen towel',
			'gift for grandma',
			'autumn',
			'leaf'
		];
		await renderRow({ ...mapleNapkin, tags });

		await expect.element(page.getByTitle(/leaf$/)).toBeVisible();
		const line = page.getByRole('link').element().querySelector('.fitting-tags')!;
		const shown = [...line.querySelectorAll('.tag:not(.left-out)')];
		const hiddenCount = Number(line.querySelector('[title]')!.textContent);
		expect(shown.length + hiddenCount).toBe(tags.length);
		expect(shown.length).toBeGreaterThan(1);
		const lineEnd = line.getBoundingClientRect().right;
		for (const element of line.querySelectorAll(':scope > :not(.left-out)')) {
			expect(element.getBoundingClientRect().right).toBeLessThanOrEqual(lineEnd);
		}
	});
});
