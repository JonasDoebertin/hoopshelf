import type { Locator, Page, TestInfo } from '@playwright/test';
import { expect, REQUEST_HEADERS, test } from './fixtures';

test.describe.configure({ timeout: 120_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

let patternId: number;

test.beforeEach(async ({ resetLibrary, seedPattern, setPreferredFormat }) => {
	await resetLibrary();
	await setPreferredFormat('EXP');
	patternId = await seedPattern('bernina', { changes: { status: 'saved' } });
});

function design(page: Page, name: string) {
	return page.getByRole('article', { name, exact: true });
}

/** The designs of the editor open to show their files on the phone. */
async function openEditor(page: Page, testInfo: TestInfo) {
	await page.goto(`/patterns/${patternId}/edit`);
	const fox = design(page, 'Fox');
	await expect(fox).toBeVisible();
	if (isPhone(testInfo)) await fox.getByRole('button', { expanded: false }).click();
	return fox;
}

/** The actions of a file open as a menu, on the phone as a bottom sheet. */
async function openFileActions(page: Page, testInfo: TestInfo, fox: Locator, file: string) {
	await fox.getByRole('button', { name: file }).click();
	return isPhone(testInfo) ? page.getByRole('dialog', { name: file }) : page.getByRole('menu');
}

test('an EXP downloads as a ZIP with its companions', async ({ page }) => {
	await page.goto(`/patterns/${patternId}`);

	const download = page.waitForEvent('download');
	await design(page, 'Fox').getByRole('link', { name: 'Download Fox.exp' }).click();

	expect((await download).suggestedFilename()).toBe('Fox_EXP.zip');
	await expect(page.getByText('Downloading Fox_EXP.zip · 3 files')).toBeVisible();
});

test('the editor lists companions below their EXP and deletes them with it', async ({
	page
}, testInfo) => {
	const fox = await openEditor(page, testInfo);
	await expect(fox.getByRole('listitem')).toContainText([
		'Fox.exp',
		'Fox.inf',
		'Fox.bmp',
		'Fox.pes'
	]);

	const actions = await openFileActions(page, testInfo, fox, 'Fox.exp');
	await expect(actions.getByText('Download 3 files as ZIP')).toBeVisible();
	await actions.getByText('Delete file').click();

	const prompt = page.getByRole('dialog', { name: 'Delete “Fox.exp”?' });
	await expect(prompt).toContainText('its companion files “Fox.inf” and “Fox.bmp”');
	await prompt.getByRole('button', { name: 'Delete file' }).click();

	await expect(prompt).toBeHidden();
	await expect(fox.getByRole('listitem')).toHaveCount(2);
	await expect(fox.getByRole('listitem')).toContainText(['Fox.pes', 'Fox.art80']);
});

test('the menu entry for an EXP with companions fits in German', async ({
	page,
	request
}, testInfo) => {
	const response = await request.patch('/api/settings', {
		headers: REQUEST_HEADERS,
		data: { language: 'de' }
	});
	expect(response.status(), await response.text()).toBe(200);
	const fox = await openEditor(page, testInfo);

	const actions = await openFileActions(page, testInfo, fox, 'Fox.exp');

	const entry = actions.getByText('3 Dateien als ZIP herunterladen');
	await expect(entry).toBeVisible();
	expect(await entry.evaluate((label) => label.scrollWidth <= label.clientWidth)).toBe(true);
});
