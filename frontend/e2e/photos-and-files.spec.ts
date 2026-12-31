import type { Page, TestInfo } from '@playwright/test';
import { checkScreen } from './a11y';
import { expect, REQUEST_HEADERS, test } from './fixtures';

test.describe.configure({ timeout: 120_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

let patternId: number;

test.beforeEach(async ({ resetLibrary, seedPattern }) => {
	await resetLibrary();
	patternId = await seedPattern('autumn_leaves', { changes: { status: 'saved' } });
});

async function openEditor(page: Page) {
	await page.goto(`/patterns/${patternId}/edit`);
	await expect(page.getByRole('button', { name: 'Add photos' })).toBeVisible();
}

/** Any picture does as a photo, such as one of the page itself. */
async function photo(page: Page, name: string) {
	return { name, mimeType: 'image/png', buffer: await page.screenshot() };
}

const pdf = async (page: Page, name: string) => ({
	name,
	mimeType: 'application/pdf',
	buffer: await page.pdf()
});

const textFile = (name: string) => ({
	name,
	mimeType: 'text/plain',
	buffer: Buffer.from('Madeira 1147\n')
});

const photoButton = (page: Page, name: string) =>
	page.getByRole('button', { name: `More actions for ${name}` });

/** The actions of a photo or file open as a menu, on the phone as a bottom sheet. */
function actionsOf(page: Page, testInfo: TestInfo, file: string) {
	return isPhone(testInfo) ? page.getByRole('dialog', { name: file }) : page.getByRole('menu');
}

test('adds photos, uses one as cover and deletes it again', async ({ page }, testInfo) => {
	await openEditor(page);
	const heic = { name: 'IMG_2047.heic', mimeType: 'image/heic', buffer: Buffer.from('heic') };
	await page
		.getByTestId('add-photos-input')
		.setInputFiles([await photo(page, 'Towel.png'), heic, await photo(page, 'Cushion.png')]);

	await expect(photoButton(page, 'Towel.png')).toBeVisible();
	await expect(photoButton(page, 'Cushion.png')).toBeVisible();
	await expect(page.getByText('Use a JPG, PNG, WebP, GIF or BMP photo.')).toBeVisible();
	await checkScreen(page, testInfo, 'Editor with added photos');
	await page.getByRole('button', { name: 'Dismiss IMG_2047.heic' }).click();
	await expect(page.getByText('IMG_2047.heic')).toBeHidden();

	await photoButton(page, 'Towel.png').click();
	const actions = actionsOf(page, testInfo, 'Towel.png');
	await checkScreen(page, testInfo, 'Photo actions', actions);
	await actions.getByText('Set as cover').click();
	await photoButton(page, 'Towel.png').click();
	await expect(actions.getByText('Download photo')).toBeVisible();
	await expect(actions.getByText('Set as cover')).toBeHidden();
	await actions.getByText('Delete photo').click();
	const prompt = page.getByRole('dialog', { name: 'Delete this photo?' });
	await expect(prompt).toContainText('the original ZIP has no copy');
	await checkScreen(page, testInfo, 'Delete photo prompt', prompt);
	await prompt.getByRole('button', { name: 'Delete photo' }).click();

	await expect(photoButton(page, 'Towel.png')).toBeHidden();
	await expect(photoButton(page, 'Cushion.png')).toBeVisible();
	await expect(page.getByText('Cover', { exact: true }).last()).toBeVisible();
});

test('hides a photo from the ZIP everywhere until it is shown again', async ({
	page
}, testInfo) => {
	await openEditor(page);
	const zipPhoto = photoButton(page, 'Herbst_Vorschau.jpg');
	await zipPhoto.click();
	await actionsOf(page, testInfo, 'Herbst_Vorschau.jpg').getByText('Hide photo').click();

	const toggle = page.getByRole('button', { name: 'Hidden photos (1)' });
	await expect(toggle).toBeFocused();
	await expect(zipPhoto).toBeHidden();
	await toggle.click();
	await checkScreen(page, testInfo, 'Editor with a hidden photo');

	await page.getByRole('button', { name: 'Done' }).click();
	await expect(page).toHaveURL(`/patterns/${patternId}`);
	await expect(page.getByRole('img', { name: /^Photo of / })).toHaveCount(0);

	await openEditor(page);
	await toggle.click();
	await page.getByRole('button', { name: 'Show again: Herbst_Vorschau.jpg' }).click();
	await expect(zipPhoto).toBeVisible();
	await expect(toggle).toBeHidden();
});

test('adds files, which are searchable, renames and deletes them', async ({ page }, testInfo) => {
	await openEditor(page);
	const zip = { name: 'More.zip', mimeType: 'application/zip', buffer: Buffer.from('PK') };
	await page
		.getByTestId('add-files-input')
		.setInputFiles([await pdf(page, 'Stabiliser.pdf'), zip, textFile('Threads.txt')]);

	const files = page.getByRole('region', { name: 'Instructions & other files' });
	const instruction = files.getByRole('article', { name: 'Stabiliser.pdf' });
	await expect(instruction).toContainText('Added by you');
	await expect(files.getByText('Threads.txt')).toBeVisible();
	await expect(files.getByText('Upload them as a new pattern.')).toBeVisible();
	await checkScreen(page, testInfo, 'Editor with added files');

	await instruction.getByRole('button', { name: 'Actions for Stabiliser.pdf' }).click();
	await actionsOf(page, testInfo, 'Stabiliser.pdf').getByText('Rename…').click();
	const prompt = page.getByRole('dialog', { name: 'Rename file' });
	const field = prompt.getByRole('textbox', { name: 'File name' });
	await expect(field).toBeFocused();
	await field.fill('Herbst_Anleitung');
	await field.press('Enter');
	await expect(
		prompt.getByText('Another file in this pattern already has this name.')
	).toBeVisible();
	await checkScreen(page, testInfo, 'Rename prompt', prompt);
	await field.fill('Stabiliser table');
	await prompt.getByRole('button', { name: 'Rename' }).click();
	await expect(prompt).toBeHidden();
	const renamed = files.getByRole('article', { name: 'Stabiliser table.pdf' });
	await expect(renamed).toBeVisible();
	await expect(
		renamed.getByRole('button', { name: 'Actions for Stabiliser table.pdf' })
	).toBeFocused();

	await files.getByRole('button', { name: 'Actions for Threads.txt' }).click();
	await actionsOf(page, testInfo, 'Threads.txt').getByText('Delete file').click();
	const question = page.getByRole('dialog', { name: 'Delete “Threads.txt”?' });
	await expect(question).toContainText('You added this file yourself');
	await question.getByRole('button', { name: 'Delete file' }).click();
	await expect(files.getByText('Threads.txt')).toBeHidden();
});

test('waits for a photo that is still on its way before it leaves the page', async ({ page }) => {
	await openEditor(page);
	let release = () => {};
	const released = new Promise<void>((resolve) => (release = resolve));
	await page.route(`**/api/patterns/${patternId}/files?*`, async (route) => {
		await released;
		await route.continue();
	});
	await page.getByTestId('add-photos-input').setInputFiles(await photo(page, 'Late.png'));
	await expect(page.getByRole('progressbar', { name: 'Uploading Late.png' })).toBeVisible();

	await page.getByRole('button', { name: 'Done' }).click();
	await expect(page).toHaveURL(`/patterns/${patternId}/edit`);
	release();

	await expect(page).toHaveURL(`/patterns/${patternId}`);
	await expect(page.getByRole('img', { name: /^Photo of / })).not.toHaveCount(0);
});

test('the texts for photos and files fit in German', async ({ page, request }, testInfo) => {
	const response = await request.patch('/api/settings', {
		headers: REQUEST_HEADERS,
		data: { language: 'de' }
	});
	expect(response.status(), await response.text()).toBe(200);
	await page.goto(`/patterns/${patternId}/edit`);
	await page.getByTestId('add-photos-input').setInputFiles(await photo(page, 'Handtuch.png'));
	const added = page.getByRole('button', { name: 'Weitere Aktionen für Handtuch.png' });
	await expect(added).toBeVisible();

	await added.click();
	const actions = actionsOf(page, testInfo, 'Handtuch.png');
	for (const name of ['Als Titelbild setzen', 'Foto herunterladen', 'Foto löschen']) {
		const label = actions.getByText(name);
		await expect(label).toBeVisible();
		expect(await label.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(
			true
		);
	}
});
