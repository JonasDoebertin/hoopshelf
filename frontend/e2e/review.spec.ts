import type { Page, TestInfo } from '@playwright/test';
import { expect, reviewNowLink, test } from './fixtures';

test.describe.configure({ mode: 'serial', timeout: 120_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

const NOT_STORED = 'Your change wasn’t saved, so you stay on this page.';

async function chooseZip(page: Page, testInfo: TestInfo, file: string) {
	const chooser = page.waitForEvent('filechooser');
	if (isPhone(testInfo)) {
		await page.getByTestId('phone-tab-bar').getByRole('link', { name: 'Upload' }).click();
		await page.getByRole('button', { name: 'Choose ZIP files' }).click();
	} else {
		await page.getByTestId('top-bar').getByRole('button', { name: 'Upload' }).click();
	}
	await (await chooser).setFiles(file);
	await expect(page.getByText('Ready to review')).toBeVisible({ timeout: 60_000 });
}

/** Uploads a sample ZIP from the library and opens its review. */
async function uploadAndReview(page: Page, testInfo: TestInfo, zip: string) {
	await page.goto('/');
	await chooseZip(page, testInfo, zip);
	await reviewNowLink(page).click();
	await expect(page.getByRole('heading', { level: 1, name: 'Review new pattern' })).toBeVisible();
}

async function uploadForLater(page: Page, testInfo: TestInfo, zip: string) {
	await page.goto('/');
	await chooseZip(page, testInfo, zip);
	await page.getByRole('button', { name: 'Later' }).click();
	await expect(page).toHaveURL(/\/$/);
}

function patternChange(page: Page) {
	return page.waitForResponse(
		(response) =>
			/\/api\/patterns\/\d+$/.test(response.url()) && response.request().method() === 'PATCH'
	);
}

async function leaveTheReview(page: Page, testInfo: TestInfo) {
	if (isPhone(testInfo)) {
		await page.getByTestId('phone-page-header').getByRole('link', { name: 'Back' }).click();
	} else {
		await page.getByTestId('top-bar').getByRole('link', { name: 'Library' }).click();
	}
}

/** The phone's bottom sheet confirms with a shorter label than the dialog. */
async function confirmDelete(page: Page, testInfo: TestInfo) {
	const confirm = isPhone(testInfo) ? 'Confirm' : 'Delete pattern';
	await page.getByRole('dialog').getByRole('button', { name: confirm }).click();
}

function designRow(page: Page, name: string) {
	return page.getByRole('article', { name, exact: true });
}

test('the review keeps every change and saves the pattern to the library', async ({
	page,
	sampleZip,
	allowReload
}, testInfo) => {
	await uploadAndReview(page, testInfo, await sampleZip('autumn_leaves'));
	await expect(page).toHaveURL(/\/patterns\/1\/review$/);

	const title = page.getByRole('textbox', { name: 'Title' });
	await title.fill('Autumn Leaves');
	await Promise.all([patternChange(page), title.press('Tab')]);
	allowReload();
	await page.reload();
	await expect(page.getByRole('textbox', { name: 'Title' })).toHaveValue('Autumn Leaves');

	const category = page.getByRole('combobox', { name: 'Category' });
	await category.fill('Seasons');
	await Promise.all([
		patternChange(page),
		page.getByRole('option', { name: 'Create category “Seasons”' }).click()
	]);
	await expect(category).toHaveValue('Seasons');

	const tags = page.getByRole('textbox', { name: 'Tags' });
	await tags.fill('baby');
	await Promise.all([patternChange(page), tags.press('Enter')]);
	await expect(page.getByText('baby', { exact: true })).toBeVisible();

	const stitchPreview = page.getByRole('listitem').filter({ hasText: 'Stitch preview' }).first();
	await Promise.all([
		patternChange(page),
		stitchPreview.getByRole('button', { name: 'Set as cover' }).click()
	]);
	await expect(stitchPreview.getByText('Cover', { exact: true })).toBeVisible();

	if (!isPhone(testInfo)) {
		await expect(
			page.getByTestId('top-bar').getByRole('link', { name: 'To review 1' })
		).toBeVisible();
	}
	await page
		.getByRole('button', { name: isPhone(testInfo) ? 'Save' : 'Save to library', exact: true })
		.click();

	await expect(page).toHaveURL(/\/patterns\/1$/);
	if (isPhone(testInfo)) {
		await page.goto('/');
		const card = page.getByTestId('pattern-grid').getByRole('link');
		await expect(card).toContainText('Autumn Leaves');
	} else {
		await expect(
			page.getByTestId('top-bar').getByRole('link', { name: 'To review', exact: true })
		).toBeVisible();
	}
});

test('a stray file of a large set moves into the design it belongs to', async ({
	page,
	sampleZip
}, testInfo) => {
	await uploadAndReview(page, testInfo, await sampleZip('school_alphabet'));

	await expect(page.getByText('27 designs · 78 files')).toBeVisible();
	await expect(
		page.getByText(
			'2 designs need a look: “ABC_O” has only a PES file, and Schul_ABC_O has none. The file probably belongs to Schul_ABC_O.'
		)
	).toBeVisible();

	if (isPhone(testInfo)) {
		await page.getByRole('button', { name: 'Needs a look · 2' }).click();
	} else {
		await page.getByRole('button', { name: 'Show them' }).click();
	}
	await expect(page.getByRole('article')).toHaveCount(2);
	await expect(page.getByText('Showing 2 of 27 designs')).toBeVisible();

	if (isPhone(testInfo)) {
		await designRow(page, 'ABC_O').getByRole('button', { name: /ABC_O/, expanded: false }).click();
		await page.getByRole('button', { name: 'Actions for ABC_O.pes' }).click();
		const sheet = page.getByRole('dialog', { name: 'ABC_O.pes' });
		await expect(sheet).toContainText('Only file in “ABC_O”. The name points to Schul_ABC_O.');
		await sheet.getByRole('button', { name: 'Move to design…' }).click();
		await page
			.getByRole('dialog', { name: 'Move to design' })
			.getByRole('button', { name: 'Move to Schul_ABC_O' })
			.click();
	} else {
		await designRow(page, 'ABC_O')
			.getByRole('button', { name: 'PES, needs a look: ABC_O.pes' })
			.click();
		await page.getByRole('menuitem', { name: 'Move to design…' }).click();
		const picker = page.getByRole('dialog', { name: 'Move “ABC_O.pes” to…' });
		await expect(picker.getByRole('option').first()).toContainText('Schul_ABC_O');
		await picker.getByRole('option').first().click();
	}

	await expect(page.getByText('26 designs · 78 files')).toBeVisible();
	await expect(page.getByText('2 designs need a look', { exact: false })).toBeHidden();
	await expect(page.getByRole('article')).toHaveCount(26);
	await expect(designRow(page, 'ABC_O')).toBeHidden();
});

test('a duplicate upload can be saved anyway or discarded', async ({
	page,
	sampleZip
}, testInfo) => {
	await uploadForLater(page, testInfo, await sampleZip('herbst_basics'));
	await uploadAndReview(page, testInfo, await sampleZip('autumn_leaves'));

	const warning = isPhone(testInfo)
		? 'are identical to files in your pattern'
		: 'are identical to files in';
	await expect(page.getByText(warning, { exact: false })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Save anyway' })).toBeVisible();
	if (isPhone(testInfo)) {
		await expect(page.getByText('Designs in this upload')).toBeVisible();
		await expect(page.getByText('Same files as in', { exact: false })).toBeVisible();
	}

	await page.getByRole('button', { name: 'Discard upload' }).click();
	await confirmDelete(page, testInfo);

	await expect(page).toHaveURL(/\/to-review$/);
	await expect(page.getByTestId('pattern-grid').getByRole('link')).toHaveCount(1);
});

test('a discarded upload leaves the library empty again', async ({ page, sampleZip }, testInfo) => {
	await uploadAndReview(page, testInfo, await sampleZip('autumn_leaves'));

	if (isPhone(testInfo)) {
		await page.getByRole('button', { name: 'More actions', exact: true }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Discard upload' }).click();
	} else {
		await page.getByRole('button', { name: 'Discard upload' }).click();
	}
	await confirmDelete(page, testInfo);

	await expect(page).toHaveURL(/\/to-review$/);
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
});

test('notes typed right before leaving are kept', async ({ page, sampleZip }, testInfo) => {
	await uploadAndReview(page, testInfo, await sampleZip('autumn_leaves'));

	await page.getByRole('textbox', { name: 'Notes (your own instructions)' }).fill('Linen, 30 wt');
	await leaveTheReview(page, testInfo);
	await expect(page).toHaveURL(isPhone(testInfo) ? /\/to-review$/ : /\/$/);

	await page.goto('/patterns/1/review');
	await expect(page.getByRole('textbox', { name: 'Notes (your own instructions)' })).toHaveValue(
		'Linen, 30 wt'
	);
});

test('she stays on the review when a change could not be stored', async ({
	page,
	sampleZip
}, testInfo) => {
	await uploadAndReview(page, testInfo, await sampleZip('autumn_leaves'));
	await page.route(/\/api\/patterns\/\d+$/, (route) =>
		route.request().method() === 'PATCH'
			? route.fulfill({ status: 503, body: 'Service unavailable' })
			: route.fallback()
	);

	await page.getByRole('textbox', { name: 'Notes (your own instructions)' }).fill('Linen, 30 wt');
	await leaveTheReview(page, testInfo);

	await expect(page.getByText(NOT_STORED, { exact: false })).toBeVisible();
	await expect(page).toHaveURL(/\/patterns\/1\/review$/);
	await expect(page.getByRole('textbox', { name: 'Notes (your own instructions)' })).toHaveValue(
		'Linen, 30 wt'
	);
});
