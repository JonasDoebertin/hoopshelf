import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import PatternCard from './PatternCard.svelte';
import { THUMB_MAX_PX } from './image-size.js';

type PatternSummary = components['schemas']['PatternSummary'];

const COVER_URL = 'data:image/gif;base64,R0lGODlhAQABAAAAACw=';

const autumnLeaves: PatternSummary = {
	id: 1,
	title: 'Autumn Leaves Set',
	status: 'saved',
	category: { id: 2, name: 'Seasons' },
	tags: [],
	design_count: 6,
	cover: { id: 7, kind: 'photo', thumb_url: COVER_URL },
	formats: ['EXP', 'PES', 'JEF', 'DST'],
	preferred_format: 'EXP',
	has_preferred_format: true,
	created_at: '2026-12-18T10:00:00Z',
	match: null
};

const christmasGnome: PatternSummary = {
	...autumnLeaves,
	id: 4,
	title: 'Christmas Gnome',
	status: 'to_review',
	category: null,
	design_count: 2,
	cover: null,
	formats: ['PES', 'JEF', 'HUS'],
	has_preferred_format: false
};

async function renderCard(pattern: PatternSummary) {
	const screen = await render(PatternCard, { pattern });
	return screen.container;
}

describe('PatternCard', () => {
	it('shows the preferred format first and the other formats beside it', async () => {
		await renderCard(autumnLeaves);

		await expect.element(page.getByText('Autumn Leaves Set')).toBeVisible();
		await expect.element(page.getByText('Seasons · 6 designs')).toBeVisible();
		await expect.element(page.getByText('EXP', { exact: true })).toBeVisible();
		await expect.element(page.getByText('+ PES, JEF, DST')).toBeInTheDocument();
		await expect.element(page.getByText('To review')).not.toBeInTheDocument();
	});

	it('says when the preferred format is missing and lists the formats there are', async () => {
		await renderCard(christmasGnome);

		await expect.element(page.getByText('No EXP')).toBeVisible();
		await expect.element(page.getByText('PES, JEF, HUS')).toBeInTheDocument();
		await expect.element(page.getByText('2 designs', { exact: true })).toBeVisible();
	});

	it('marks a pattern still to review and links to its review', async () => {
		await renderCard(christmasGnome);

		await expect.element(page.getByText('To review')).toBeVisible();
		await expect
			.element(page.getByRole('link', { name: /Christmas Gnome/ }))
			.toHaveAttribute('href', '/patterns/4/review');
	});

	it('shows the cover thumbnail or a neutral placeholder', async () => {
		const withCover = await renderCard(autumnLeaves);
		expect(withCover.querySelector('img')?.getAttribute('src')).toBe(COVER_URL);

		const cover = withCover.querySelector('img');
		expect(cover?.getAttribute('loading')).toBe('lazy');
		expect(cover?.getAttribute('width')).toBe(String(THUMB_MAX_PX));
		expect(cover?.getAttribute('height')).toBe(String(THUMB_MAX_PX));

		const withoutCover = await renderCard(christmasGnome);
		expect(withoutCover.querySelector('img')).toBeNull();
		expect(withoutCover.querySelector('[data-placeholder]')).not.toBeNull();
	});

	it('picks the pattern instead of opening it while patterns are selected', async () => {
		const onselect = vi.fn();
		await render(PatternCard, { pattern: autumnLeaves, onselect, selected: true });

		const card = page.getByRole('checkbox', { name: /Autumn Leaves Set/ });
		await expect.element(card).toBeChecked();
		await expect.element(page.getByRole('link')).not.toBeInTheDocument();
		await card.click();

		expect(onselect).toHaveBeenCalledOnce();
	});
});
