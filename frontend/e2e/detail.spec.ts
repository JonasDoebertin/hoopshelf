import type { Page, TestInfo } from '@playwright/test';
import { expect, test } from './fixtures';

test.describe.configure({ timeout: 120_000 });

const ZIP_NAME = 'Herbstblaetter_2026.zip';
const TITLE = 'Herbstblätter – Autumn Leaves Set';

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

const title = (page: Page, text: string) =>
	page.getByRole('heading', { level: 1, name: text, exact: true });

test.beforeEach(async ({ page, seedPattern, setPreferredFormat }) => {
	await setPreferredFormat('EXP');
	await seedPattern('autumn_leaves', {
		fileName: ZIP_NAME,
		changes: { title: TITLE, notes: 'Linen, 30 wt', status: 'saved' }
	});
	await page.goto('/patterns/1');
	await expect(title(page, TITLE)).toBeVisible();
});

async function downloadOf(page: Page, start: () => Promise<void>) {
	const download = page.waitForEvent('download');
	await start();
	return (await download).suggestedFilename();
}

/** The phone keeps the less frequent actions in a sheet behind "More actions". */
async function openMoreActions(page: Page, testInfo: TestInfo) {
	if (isPhone(testInfo)) {
		await page.getByRole('button', { name: 'More actions', exact: true }).click();
		return page.getByRole('dialog', { name: TITLE });
	}
	return page.locator('main');
}

test('the pattern downloads as a whole, file by file and as the original ZIP', async ({
	page
}, testInfo) => {
	const all = await downloadOf(page, () =>
		page.getByRole('link', { name: 'Download all as EXP' }).click()
	);
	expect(all).toBe('Herbstblätter-Autumn-Leaves-Set_EXP.zip');
	await expect(
		page.getByText('Downloading Herbstblätter-Autumn-Leaves-Set_EXP.zip · 6 files')
	).toBeVisible();

	const single = await downloadOf(page, () =>
		page.getByRole('link', { name: 'Download HB_eiche_100.exp' }).click()
	);
	expect(single).toBe('HB_eiche_100.exp');

	const actions = await openMoreActions(page, testInfo);
	const original = await downloadOf(page, () =>
		actions.getByRole('link', { name: 'Original ZIP' }).click()
	);
	expect(original).toBe(ZIP_NAME);
});

test('another format downloads under its own name', async ({ page }, testInfo) => {
	let entry = page.getByRole('menuitem', { name: /^PES · 6 files/ });
	if (isPhone(testInfo)) {
		const actions = await openMoreActions(page, testInfo);
		entry = actions.getByRole('link', { name: /^PES\s*6 files/ });
	} else {
		await page.getByRole('button', { name: 'Other format' }).click();
	}

	const other = await downloadOf(page, () => entry.click());

	expect(other).toBe('Herbstblätter-Autumn-Leaves-Set_PES.zip');
	await expect(
		page.getByText('Downloading Herbstblätter-Autumn-Leaves-Set_PES.zip · 6 files')
	).toBeVisible();
});

test('the PDF instructions open in the browser', async ({ page }, testInfo) => {
	if (isPhone(testInfo)) await page.getByRole('tab', { name: 'Instructions' }).click();

	const open = page.getByRole('link', { name: 'Open Herbst_Anleitung.pdf' });
	await expect(open).toHaveAttribute('target', '_blank');
	const viewUrl = await open.getAttribute('href');
	expect(viewUrl).not.toBeNull();

	const response = await page.request.get(viewUrl ?? '');
	expect(response.status()).toBe(200);
	expect(response.headers()['content-type']).toBe('application/pdf');
});

test('the first page of the PDF opens it too', async ({ page }, testInfo) => {
	if (isPhone(testInfo)) await page.getByRole('tab', { name: 'Instructions' }).click();
	const document = page.getByRole('article', { name: 'Herbst_Anleitung.pdf' });

	const drawnPage = document.locator('img');
	await drawnPage.scrollIntoViewIfNeeded();
	await expect(drawnPage).toHaveJSProperty('naturalWidth', 684);

	await expect(document.locator('a.page')).toHaveAttribute('target', '_blank');
	await expect(document.locator('a.page')).toHaveAttribute(
		'href',
		(await document.getByRole('link').getAttribute('href')) ?? ''
	);
});

test('an edited title shows on the pattern page', async ({ page }) => {
	await page.getByRole('link', { name: 'Edit' }).click();
	await expect(page).toHaveURL(/\/patterns\/1\/edit$/);
	await expect(page.getByRole('heading', { level: 1, name: 'Edit pattern' })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Discard upload' })).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Finish later' })).toHaveCount(0);

	await page.getByRole('textbox', { name: 'Title' }).fill('Autumn Leaves Set');
	await page.getByRole('button', { name: 'Done' }).click();

	await expect(page).toHaveURL(/\/patterns\/1$/);
	await expect(title(page, 'Autumn Leaves Set')).toBeVisible();
});

test('a deleted pattern leaves the library empty', async ({ page }, testInfo) => {
	const actions = await openMoreActions(page, testInfo);
	await actions.getByRole('button', { name: 'Delete', exact: true }).click();

	const prompt = page.getByRole('dialog', { name: `Delete “${TITLE}”?` });
	if (isPhone(testInfo)) {
		await expect(prompt).toHaveAccessibleDescription(
			'6 designs, 27 files and the original ZIP are deleted. This can’t be undone.'
		);
	}
	const confirm = isPhone(testInfo) ? 'Confirm' : 'Delete pattern';
	await prompt.getByRole('button', { name: confirm }).click();

	await expect(page).toHaveURL(/\/$/);
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
});

test('the phone shows designs, notes and instructions in tabs', async ({ page }, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone puts the sections into tabs');

	const tabs = page.getByRole('tablist');
	const designs = tabs.getByRole('tab', { name: 'Designs · 6' });
	await expect(designs).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('tabpanel')).toContainText('HB_eiche_100');

	await tabs.getByRole('tab', { name: 'Notes' }).click();
	await expect(page.getByRole('tabpanel')).toHaveText('Linen, 30 wt');

	await page.keyboard.press('ArrowRight');
	const instructions = tabs.getByRole('tab', { name: 'Instructions' });
	await expect(instructions).toBeFocused();
	await expect(instructions).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('tabpanel')).toContainText('Herbst_Anleitung.pdf');

	await page.keyboard.press('ArrowRight');
	await expect(designs).toBeFocused();
	await expect(designs).toHaveAttribute('aria-selected', 'true');
});

test('the phone keeps the chosen tab when the screen turns and after going back', async ({
	page
}, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone puts the sections into tabs');
	const notes = page.getByRole('tablist').getByRole('tab', { name: 'Notes' });
	await notes.click();

	await page.setViewportSize({ width: 844, height: 390 });
	await expect(page.getByRole('tablist')).toBeHidden();
	await page.setViewportSize({ width: 390, height: 844 });
	await expect(notes).toHaveAttribute('aria-selected', 'true');

	await page.getByRole('link', { name: 'Edit' }).click();
	await expect(page).toHaveURL('/patterns/1/edit');
	await page.goBack();
	await expect(title(page, TITLE)).toBeVisible();
	await expect(notes).toHaveAttribute('aria-selected', 'true');
});

test('the phone gallery counts along as she swipes', async ({ page }, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone swipes through the previews');

	const gallery = page.getByRole('region', { name: 'Previews' });
	await expect(gallery.getByText('1 / 7')).toBeVisible();

	await gallery.hover();
	await page.mouse.wheel(300, 0);

	await expect(gallery.getByText('2 / 7')).toBeVisible();
});
