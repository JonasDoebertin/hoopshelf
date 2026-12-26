import type { Page, TestInfo } from '@playwright/test';
import { expect, REQUEST_HEADERS, test } from './fixtures';
import { sidewaysOverflow } from './overflow';

test.describe.configure({ timeout: 180_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

/** The narrowest window of each project's range: a small Android phone and the laptop breakpoint. */
const NARROWEST_WIDTH: Record<string, number> = { phone: 360, laptop: 1200 };
const TITLE = 'Herbstlaub';

async function expectNoSidewaysScrolling(page: Page, testInfo: TestInfo, screen: string) {
	expect.soft(await sidewaysOverflow(page), `${screen} scrolls sideways`).toBeNull();
	const viewport = page.viewportSize();
	if (!viewport) return;
	const width = NARROWEST_WIDTH[testInfo.project.name];
	await page.setViewportSize({ ...viewport, width });
	expect.soft(await sidewaysOverflow(page), `${screen} at ${width} px scrolls sideways`).toBeNull();
	await page.setViewportSize(viewport);
}

test.beforeEach(async ({ request }, testInfo) => {
	test.skip(testInfo.project.name === 'tablet', 'German is checked on the phone and the laptop');
	const response = await request.patch('/api/settings', {
		headers: REQUEST_HEADERS,
		data: { language: 'de' }
	});
	expect(response.status(), await response.text()).toBe(200);
});

test('upload, review, save, search and download speak German', async ({
	page,
	sampleZip
}, testInfo) => {
	await page.goto('/');

	await test.step('empty library', async () => {
		await expect(page.getByRole('heading', { name: 'Noch keine Muster' })).toBeVisible();
		await expect(
			page.getByText(
				'Lade eine Muster-ZIP aus einem Shop hoch. Hoopshelf sortiert die Dateien und zeichnet eine Vorschau jedes Designs.'
			)
		).toBeVisible();
		await expectNoSidewaysScrolling(page, testInfo, 'empty library');
	});

	await test.step('upload', async () => {
		const chooser = page.waitForEvent('filechooser');
		if (isPhone(testInfo)) {
			await page.getByRole('link', { name: 'Erstes Muster hochladen' }).click();
			await expect(page.getByRole('heading', { name: 'Muster hinzufügen' })).toBeVisible();
			await expect(
				page.getByText(
					'Wähle die ZIPs, die du gerade heruntergeladen hast. Meist liegen sie unter Dateien → Downloads.'
				)
			).toBeVisible();
			await expectNoSidewaysScrolling(page, testInfo, 'upload');
			await page.getByRole('button', { name: 'ZIP-Dateien auswählen' }).click();
		} else {
			await page.getByRole('button', { name: 'Erstes Muster hochladen' }).click();
		}
		await (await chooser).setFiles(await sampleZip('autumn_leaves'));
		await page.getByText('Entpacken', { exact: true }).first().waitFor();
		if (isPhone(testInfo)) {
			await expect(
				page.getByRole('heading', { name: 'Dein Muster wird hinzugefügt' })
			).toBeVisible();
		}
		await expect(page.getByText('Bereit zum Prüfen')).toBeVisible({ timeout: 60_000 });
		await expect(page.getByText('6 Designs · 4 Formate')).toBeVisible();
		await expectNoSidewaysScrolling(page, testInfo, 'ready to review');
		await page.getByRole('link', { name: 'Jetzt prüfen' }).click();
	});

	await test.step('review', async () => {
		await expect(
			page.getByRole('heading', { level: 1, name: 'Neues Muster prüfen' })
		).toBeVisible();
		await expect(page.getByRole('heading', { name: 'Details', exact: true })).toBeVisible();
		await expect(page.getByRole('combobox', { name: 'Kategorie' })).toBeVisible();
		await expectNoSidewaysScrolling(page, testInfo, 'review');
		await page.getByRole('textbox', { name: 'Titel' }).fill(TITLE);
	});

	await test.step('save', async () => {
		await page
			.getByRole('button', {
				name: isPhone(testInfo) ? 'Speichern' : 'In Bibliothek speichern',
				exact: true
			})
			.click();
		await expect(page).toHaveURL(/\/patterns\/1$/);
		await expect(page.getByRole('heading', { level: 1, name: TITLE })).toBeVisible();
		await expect(page.getByRole('link', { name: 'Bearbeiten' })).toBeVisible();
		if (isPhone(testInfo)) {
			await expect(page.getByRole('tab', { name: 'Designs · 6' })).toBeVisible();
			await expect(page.getByRole('tab', { name: 'Anleitung' })).toBeVisible();
		} else {
			await expect(page.getByRole('link', { name: 'Original-ZIP' })).toBeVisible();
			await expect(page.getByRole('button', { name: 'Anderes Format' })).toBeVisible();
		}
		await expectNoSidewaysScrolling(page, testInfo, 'pattern');
	});

	await test.step('download', async () => {
		const download = page.waitForEvent('download');
		await page.getByRole('link', { name: 'Alle als PES herunterladen' }).click();
		expect((await download).suggestedFilename()).toBe(`${TITLE}_PES.zip`);
		await expect(page.getByText(`${TITLE}_PES.zip wird heruntergeladen · 6 Dateien`)).toBeVisible();
	});

	await test.step('search', async () => {
		const library = isPhone(testInfo)
			? page.getByTestId('phone-page-header').getByRole('link', { name: 'Bibliothek' })
			: page.getByTestId('top-bar').getByRole('link', { name: 'Bibliothek' });
		await library.click();
		await expect(page).toHaveURL(/\/$/);
		if (!isPhone(testInfo)) await expect(page.getByText('1 Muster · 6 Designs')).toBeVisible();
		await expect(page.getByRole('button', { name: 'Zu prüfen · 0' })).toBeVisible();
		await expectNoSidewaysScrolling(page, testInfo, 'library');

		await page.getByRole('searchbox', { name: 'Suchen' }).fill('eiche');
		await expect(
			page.getByRole('heading', { level: 1, name: 'Ergebnisse für „eiche“' })
		).toBeVisible();
		await expect(page.getByRole('status').filter({ hasText: /^1 Muster$/ })).toBeAttached();
		await expect(
			page.getByTestId('pattern-list').getByText('gefunden im Design „HB_eiche_100“')
		).toBeVisible();
		await expectNoSidewaysScrolling(page, testInfo, 'search results');
	});
});
