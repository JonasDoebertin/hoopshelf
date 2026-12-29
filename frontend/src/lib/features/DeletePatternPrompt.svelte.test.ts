import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import DeletePatternPrompt from './DeletePatternPrompt.svelte';

const zip = (id: number, otherPatterns: number) => ({
	id,
	name: `Zip_${id}.zip`,
	size_bytes: 1024,
	other_pattern_count: otherPatterns,
	download_url: `/api/patterns/1/originals/${id}`
});

async function describedAs(zips: ReturnType<typeof zip>[]) {
	await render(DeletePatternPrompt, {
		open: true,
		title: 'Acorn',
		designCount: 2,
		fileCount: 8,
		zips,
		ondelete: () => Promise.resolve(true)
	});
	return expect.element(page.getByRole('dialog', { name: 'Delete “Acorn”?' }));
}

describe('DeletePatternPrompt', () => {
	beforeEach(() => page.viewport(1280, 720));

	it('deletes the original ZIP with the last pattern that came from it', async () => {
		await (
			await describedAs([zip(1, 0)])
		).toHaveAccessibleDescription(
			'The pattern, its 2 designs, 8 files and the original ZIP are deleted. This can’t be undone.'
		);
	});

	it('keeps an original ZIP that other patterns use', async () => {
		await (
			await describedAs([zip(1, 2)])
		).toHaveAccessibleDescription(
			'The pattern, its 2 designs and 8 files are deleted. The original ZIP stays because 2 other patterns use it. This can’t be undone.'
		);
	});

	it('counts the ZIPs of a merged set', async () => {
		await (
			await describedAs([zip(1, 0), zip(2, 0)])
		).toHaveAccessibleDescription(
			'The pattern, its 2 designs, 8 files and 2 original ZIPs are deleted. This can’t be undone.'
		);
	});

	it('says on the phone that ZIPs in use stay', async () => {
		await page.viewport(390, 844);
		await (
			await describedAs([zip(1, 0), zip(2, 1)])
		).toHaveAccessibleDescription(
			'2 designs and 8 files are deleted. Original ZIPs that other patterns use stay. This can’t be undone.'
		);
	});
});
