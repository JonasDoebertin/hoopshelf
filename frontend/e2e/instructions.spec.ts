import type { Locator, Page, TestInfo } from '@playwright/test';
import { expectNoAxeViolations } from './a11y';
import { expect, REQUEST_HEADERS, test } from './fixtures';
import { sidewaysOverflow } from './overflow';

test.describe.configure({ timeout: 120_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

function design(page: Page, name: string) {
	return page.getByRole('article', { name, exact: true });
}

const filesSection = (page: Page) =>
	page.getByRole('region', { name: 'Instructions & other files' });

/** The designs of the editor open to show their files on the phone. */
async function openDesign(page: Page, testInfo: TestInfo, name: string) {
	const entry = design(page, name);
	await expect(entry).toBeVisible();
	if (isPhone(testInfo)) await entry.getByRole('button', { expanded: false }).click();
	return entry;
}

/** The actions of a file open as a menu, on the phone as a bottom sheet. */
async function openFileActions(page: Page, testInfo: TestInfo, place: Locator, file: string) {
	await place.getByRole('button', { name: `Actions for ${file}` }).click();
	return isPhone(testInfo) ? page.getByRole('dialog', { name: file }) : page.getByRole('menu');
}

test.beforeEach(async ({ resetLibrary, setPreferredFormat }) => {
	await resetLibrary();
	await setPreferredFormat('EXP');
});

test('the pattern page shows each instruction with its design', async ({
	page,
	seedPattern
}, testInfo) => {
	const id = await seedPattern('fruit_minis', { changes: { status: 'saved' } });
	await page.goto(`/patterns/${id}`);

	if (isPhone(testInfo)) {
		await page.getByRole('tab', { name: 'Instructions' }).click();
		await expect(page.getByRole('article', { name: 'Manual.pdf' })).toBeVisible();
		const rows = page.getByRole('list', { name: 'For single designs' }).getByRole('listitem');
		await expect(rows).toContainText(['Apple _Overview.pdf', 'Pear Pear.pdf']);
		await expectNoAxeViolations(page, 'instructions tab');
		return;
	}
	await expect(page.getByRole('article', { name: 'Manual.pdf' })).toBeVisible();
	await expect(design(page, 'Apple').getByRole('listitem')).toContainText([
		'Apple.exp',
		'Apple.pes',
		'_Overview.pdf'
	]);
	const open = design(page, 'Pear').getByRole('link', { name: 'Open Pear.pdf' });
	await expect(open).toHaveAttribute('target', '_blank');
});

test('an instruction moves to the whole pattern and to another design', async ({
	page,
	seedPattern
}, testInfo) => {
	const id = await seedPattern('fruit_minis', { changes: { status: 'saved' } });
	await page.goto(`/patterns/${id}/edit`);

	const apple = await openDesign(page, testInfo, 'Apple');
	const inDesign = await openFileActions(page, testInfo, apple, '_Overview.pdf');
	await expect(inDesign.getByText('Open', { exact: true })).toBeVisible();
	await inDesign.getByText('Move to the whole pattern').click();

	await expect(page.getByRole('heading', { name: 'Instructions & other files' })).toBeFocused();
	await expect(filesSection(page).getByRole('article', { name: '_Overview.pdf' })).toBeVisible();
	await expect(apple.getByText('_Overview.pdf')).toBeHidden();

	const inPattern = await openFileActions(page, testInfo, filesSection(page), 'Manual.pdf');
	await expect(inPattern.getByText('Move to the whole pattern')).toBeHidden();
	await inPattern.getByText('Move to design…').click();
	await page.getByRole('option', { name: 'Apple' }).click();
	if (isPhone(testInfo)) await page.getByRole('button', { name: 'Move to Apple' }).click();

	await expect(apple.getByText('Manual.pdf')).toBeVisible();
	await expect(filesSection(page).getByRole('article', { name: 'Manual.pdf' })).toBeHidden();
	await expectNoAxeViolations(page, 'editor with instructions');
});

test('the section says where the instructions went', async ({ page, seedPattern }, testInfo) => {
	const id = await seedPattern('fruit_minis', { changes: { status: 'saved' } });
	await page.goto(`/patterns/${id}/edit`);

	const actions = await openFileActions(page, testInfo, filesSection(page), 'Manual.pdf');
	await actions.getByText('Delete file').click();
	const prompt = page.getByRole('dialog', { name: 'Delete “Manual.pdf”?' });
	await prompt.getByRole('button', { name: 'Delete file' }).click();

	await expect(filesSection(page)).toContainText('The instructions are with their designs.');
	await expect(filesSection(page)).toContainText('Files that aren’t embroidery designs land here.');
	await expect(filesSection(page)).not.toContainText('Use ⋯');
});

test('a set in many formats keeps its names readable', async ({ page, seedPattern }, testInfo) => {
	test.skip(isPhone(testInfo), 'The phone shows no chips');
	const id = await seedPattern('many_formats', { changes: { status: 'saved' } });
	await page.goto(`/patterns/${id}/edit`);

	const row = design(page, 'Schul_ABC_Q');
	const name = row.getByRole('button', { name: 'Schul_ABC_Q', exact: true });
	await expect(name).toBeVisible();
	expect(await name.evaluate((label) => label.scrollWidth <= label.clientWidth)).toBe(true);
	await expectNoAxeViolations(page, 'editor of a set in many formats');
	const heightBefore = (await row.boundingBox())?.height;

	await name.click();
	await expect(row.getByRole('textbox', { name: 'Rename design' })).toBeFocused();
	await expect(row.getByRole('button', { name: /^PES/ })).toBeVisible();
	expect((await row.boundingBox())?.height).toBe(heightBefore);

	await page.keyboard.type('Schulalphabet_Applikation_mit_Rand_Buchstabe_Q_gross_und_klein');
	await page.keyboard.press('Enter');
	const longName = page.getByRole('button', { name: /^Schulalphabet_/ });
	const lines = await longName.evaluate(
		(label) => label.clientHeight / parseFloat(getComputedStyle(label).lineHeight)
	);
	expect(Math.round(lines)).toBe(2);
	expect(await sidewaysOverflow(page)).toBeNull();
});

test('the menu of an instruction fits in German', async ({
	page,
	request,
	seedPattern
}, testInfo) => {
	const id = await seedPattern('fruit_minis', { changes: { status: 'saved' } });
	const response = await request.patch('/api/settings', {
		headers: REQUEST_HEADERS,
		data: { language: 'de' }
	});
	expect(response.status(), await response.text()).toBe(200);
	await page.goto(`/patterns/${id}/edit`);

	const pear = await openDesign(page, testInfo, 'Pear');
	await pear.getByRole('button', { name: 'Aktionen für Pear.pdf' }).click();

	const entry = page.getByText('Zum ganzen Muster verschieben');
	await expect(entry).toBeVisible();
	expect(await entry.evaluate((label) => label.scrollWidth <= label.clientWidth)).toBe(true);
});
