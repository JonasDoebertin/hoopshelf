import { page } from 'vitest/browser';
import { afterEach, describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import DownloadActions from './DownloadActions.svelte';

type DownloadOut = components['schemas']['DownloadOut'];

const KB = 1024;

function download(format: string, isPreferred = false): DownloadOut {
	return { format, file_count: 6, total_bytes: 254 * KB, is_preferred: isPreferred };
}

const withExp = [download('EXP', true), download('PES'), download('JEF'), download('DST')];
const withoutExp = [download('PES'), download('JEF'), download('HUS')];

function keepDownloadsInTheTest(event: MouseEvent) {
	if ((event.target as Element).closest('a[download]')) event.preventDefault();
}

describe('DownloadActions', () => {
	afterEach(() => {
		toasts.clear();
		document.removeEventListener('click', keepDownloadsInTheTest, { capture: true });
	});

	it('downloads all files of the preferred format and offers the others', async () => {
		setLocale('en');
		await render(DownloadActions, {
			patternId: 1,
			title: 'Autumn Leaves Set',
			preferredFormat: 'EXP',
			downloads: withExp
		});

		const all = page.getByRole('link', { name: 'Download all as EXP' });
		await expect.element(all).toHaveAttribute('href', '/api/patterns/1/download?format=EXP');
		await expect.element(all).toHaveAttribute('download');
		await expect.element(page.getByText('6 files · 254 KB')).toBeVisible();
		await expect.element(page.getByText('No EXP')).not.toBeInTheDocument();

		await page.getByRole('button', { name: 'Other format' }).click();
		const items = page.getByRole('menuitem');
		await expect.element(items.nth(0)).toHaveAccessibleName(/^PES · 6 files/);
		await expect.element(items.nth(1)).toHaveAccessibleName(/^JEF · 6 files/);
		await expect.element(items.nth(2)).toHaveAccessibleName(/^DST · 6 files/);
		expect(items.elements()).toHaveLength(3);
		await expect
			.element(page.getByRole('menuitem', { name: /^PES/ }))
			.toHaveAttribute('href', '/api/patterns/1/download?format=PES');
	});

	it('names the archive in a toast once she downloads it', async () => {
		setLocale('en');
		document.addEventListener('click', keepDownloadsInTheTest, { capture: true });
		await render(DownloadActions, {
			patternId: 1,
			title: 'Autumn Leaves Set',
			preferredFormat: 'EXP',
			downloads: withExp
		});

		await page.getByRole('link', { name: 'Download all as EXP' }).click();

		expect(toasts.items.map((toast) => toast.text)).toEqual([
			'Downloading Autumn-Leaves-Set_EXP.zip · 6 files'
		]);
	});

	it('names the archive of another format in a toast too', async () => {
		setLocale('en');
		document.addEventListener('click', keepDownloadsInTheTest, { capture: true });
		await render(DownloadActions, {
			patternId: 1,
			title: 'Autumn Leaves Set',
			preferredFormat: 'EXP',
			downloads: withExp
		});

		await page.getByRole('button', { name: 'Other format' }).click();
		await page.getByRole('menuitem', { name: /^JEF/ }).click();

		expect(toasts.items.map((toast) => toast.text)).toEqual([
			'Downloading Autumn-Leaves-Set_JEF.zip · 6 files'
		]);
		await expect.element(page.getByRole('menu')).not.toBeInTheDocument();
	});

	it('marks a pattern without the preferred format and offers the first format instead', async () => {
		setLocale('en');
		await render(DownloadActions, {
			patternId: 1,
			title: 'Autumn Leaves Set',
			preferredFormat: 'EXP',
			downloads: withoutExp
		});

		await expect.element(page.getByText('No EXP')).toBeVisible();
		await expect
			.element(page.getByRole('link', { name: 'Download all as PES' }))
			.toHaveAttribute('href', '/api/patterns/1/download?format=PES');

		await page.getByRole('button', { name: 'Other format' }).click();
		expect(page.getByRole('menuitem').elements()).toHaveLength(2);
	});

	it('leaves out the other formats when there is only one', async () => {
		setLocale('en');
		await render(DownloadActions, {
			patternId: 1,
			title: 'Autumn Leaves Set',
			preferredFormat: 'EXP',
			downloads: [download('EXP', true)]
		});

		await expect.element(page.getByRole('link', { name: 'Download all as EXP' })).toBeVisible();
		await expect
			.element(page.getByRole('button', { name: 'Other format' }))
			.not.toBeInTheDocument();
	});
});
