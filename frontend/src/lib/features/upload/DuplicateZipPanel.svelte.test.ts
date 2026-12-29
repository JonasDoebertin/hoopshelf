import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import DuplicateZipPanel from './DuplicateZipPanel.svelte';

const existing: components['schemas']['PatternSummary'] = {
	id: 1,
	title: 'Autumn Leaves Set',
	category: { id: 2, name: 'Seasons' },
	cover: null,
	created_at: '2026-12-18T10:00:00Z',
	design_count: 6,
	formats: ['PES'],
	has_preferred_format: true,
	match: null,
	preferred_format: 'PES',
	status: 'to_review',
	tags: []
};

async function renderPanel(variant: 'corner' | 'phone' = 'corner', patterns = [existing]) {
	const onopen = vi.fn<(event: MouseEvent) => void>((event) => event.preventDefault());
	const onclose = vi.fn<() => void>();
	await render(DuplicateZipPanel, {
		filename: 'Herbstblaetter_2026.zip',
		existing: patterns,
		uploadedAt: '2026-12-18T10:00:00Z',
		onopen,
		onclose,
		variant
	});
	return { onopen, onclose };
}

describe('DuplicateZipPanel', () => {
	it('tells when the same ZIP was uploaded and shows the existing pattern', async () => {
		await renderPanel();

		await expect.element(page.getByText('You already have this pattern')).toBeVisible();
		await expect
			.element(
				page.getByText(
					'Herbstblaetter_2026.zip is identical to a ZIP you uploaded on 18 Dec 2026. Nothing new was added.'
				)
			)
			.toBeVisible();
		await expect.element(page.getByText('Seasons · 6 designs')).toBeVisible();
		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
	});

	it('opens the existing pattern', async () => {
		const { onopen } = await renderPanel();

		const open = page.getByRole('link', { name: 'Open existing pattern' });
		await expect.element(open).toHaveAttribute('href', '/patterns/1/review');
		await open.click();

		expect(onopen).toHaveBeenCalledOnce();
	});

	it('leads to every pattern the ZIP was split into', async () => {
		const acorn = { ...existing, id: 2, title: 'Acorn', status: 'saved' } as const;
		await renderPanel('corner', [existing, acorn]);

		await expect.element(page.getByText('You already have these patterns')).toBeVisible();
		await expect
			.element(page.getByRole('link', { name: 'Autumn Leaves Set Seasons · 6 designs' }))
			.toHaveAttribute('href', '/patterns/1/review');
		await expect
			.element(page.getByRole('link', { name: 'Acorn Seasons · 6 designs' }))
			.toHaveAttribute('href', '/patterns/2');
		await expect
			.element(page.getByRole('link', { name: 'Open existing pattern' }))
			.not.toBeInTheDocument();
	});

	it('closes with its close button', async () => {
		const { onclose } = await renderPanel();

		await page.getByRole('button', { name: 'Close' }).click();

		expect(onclose).toHaveBeenCalledOnce();
	});

	it('closes with a button below the link on the phone', async () => {
		const { onclose } = await renderPanel('phone');

		const close = page.getByRole('button', { name: 'Close' });
		await expect.element(close).toHaveTextContent('Close');
		await close.click();

		expect(onclose).toHaveBeenCalledOnce();
	});
});
