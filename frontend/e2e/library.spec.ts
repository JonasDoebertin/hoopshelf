import type { Page, TestInfo } from '@playwright/test';
import { expect, test } from './fixtures';

test.describe.configure({ mode: 'serial', timeout: 180_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

const SEARCH_DEBOUNCE_MARGIN_MS = 50;

async function markDocument(page: Page) {
	await page.evaluate(() => {
		(window as unknown as { sameDocument: boolean }).sameDocument = true;
	});
}

async function expectSameDocument(page: Page) {
	expect(
		await page.evaluate(() => (window as unknown as { sameDocument?: boolean }).sameDocument)
	).toBe(true);
}

const cards = (page: Page) => page.getByTestId('pattern-grid').getByRole('link');
const rows = (page: Page) => page.getByTestId('pattern-list').getByRole('link');
const filterBar = (page: Page) => page.getByRole('group', { name: 'Filters' });

async function cardTitles(page: Page) {
	return cards(page).locator('.title').allTextContents();
}

async function chooseFromMenu(page: Page, testInfo: TestInfo, chip: RegExp, option: string) {
	await filterBar(page).getByRole('button', { name: chip }).click();
	if (isPhone(testInfo)) {
		await page.getByRole('dialog').getByRole('button', { name: option, exact: true }).click();
	} else {
		await page.getByRole('menuitemradio', { name: option, exact: true }).click();
	}
}

test('she searches, filters and sorts the library and finds her view again', async ({
	page,
	seedLibrary,
	allowReload
}, testInfo) => {
	await seedLibrary();
	await page.goto('/');
	await markDocument(page);

	await expect(page.getByRole('heading', { level: 1, name: 'Library' })).toBeAttached();
	if (!isPhone(testInfo)) await expect(page.getByText('5 patterns · 38 designs')).toBeVisible();
	await expect(filterBar(page).getByRole('button', { name: 'To review · 2' })).toBeVisible();
	await expect(cards(page)).toHaveCount(5);
	const newestFirst = await cardTitles(page);
	const byTitle = [...newestFirst].sort((a, b) => a.localeCompare(b, 'en'));

	const search = page.getByRole('searchbox', { name: 'Search' });
	await search.pressSequentially('eiche', { delay: SEARCH_DEBOUNCE_MARGIN_MS });
	await expect(page.getByRole('heading', { level: 1, name: 'Results for “eiche”' })).toBeVisible();
	await expect(
		rows(page).filter({ hasText: 'found in design “HB_eiche_100”' }).first()
	).toBeVisible();
	await expect(page).toHaveURL(/\/\?q=eiche$/);
	await expect(search).toBeFocused();

	await page.goBack();
	await expect(page).toHaveURL(/\/$/);
	await expect(page.getByRole('searchbox', { name: 'Search' })).toHaveValue('');
	await expect(cards(page)).toHaveCount(5);

	await chooseFromMenu(
		page,
		testInfo,
		isPhone(testInfo) ? /^Sort/ : /Newest first/,
		'Title A to Z'
	);
	await expect.poll(() => cardTitles(page)).toEqual(byTitle);
	expect(byTitle).not.toEqual(newestFirst);

	await chooseFromMenu(page, testInfo, /^Category/, 'Fonts');
	await expect(cards(page)).toHaveCount(1);
	await expect(page).toHaveURL(/category=\d+/);
	await expectSameDocument(page);

	allowReload();
	await page.reload();
	await markDocument(page);
	await expect(cards(page)).toHaveCount(1);
	await expect(filterBar(page).getByRole('button', { name: 'Fonts' })).toBeVisible();

	await page.goBack();
	await expect(page).toHaveURL(/\/$/);
	await expect(cards(page)).toHaveCount(5);
	expect(await cardTitles(page)).toEqual(byTitle);
	await expectSameDocument(page);
});

test('the library keeps the sort order she chose last, whichever way she opens it', async ({
	page,
	context,
	seedBarePatterns
}, testInfo) => {
	await seedBarePatterns(3);
	const newestFirst = ['Pattern 003', 'Pattern 002', 'Pattern 001'];
	const byTitle = newestFirst.toReversed();
	const navigation = (tab: Page) =>
		tab.getByTestId(isPhone(testInfo) ? 'phone-tab-bar' : 'top-bar');
	const chooseSort = (current: RegExp, option: string) =>
		chooseFromMenu(page, testInfo, isPhone(testInfo) ? /^Sort/ : current, option);

	await page.goto('/');
	await expect.poll(() => cardTitles(page)).toEqual(newestFirst);
	await chooseSort(/Newest first/, 'Title A to Z');
	await expect.poll(() => cardTitles(page)).toEqual(byTitle);

	await navigation(page).getByRole('link', { name: 'Settings' }).click();
	await expect(page).toHaveURL(/\/settings$/);
	await navigation(page).getByRole('link', { name: 'Library' }).click();
	await expect.poll(() => cardTitles(page)).toEqual(byTitle);

	const newTab = await context.newPage();
	await newTab.goto('/?sort=newest');
	await expect.poll(() => cardTitles(newTab)).toEqual(byTitle);
	await newTab.close();

	await chooseSort(/Title A to Z/, 'Newest first');
	await expect.poll(() => cardTitles(page)).toEqual(newestFirst);
	await page.goBack();
	await expect(page).toHaveURL(/\/settings$/);
	await page.goBack();
	await expect.poll(() => cardTitles(page)).toEqual(newestFirst);
});

test('the review list shows only patterns still to review', async ({
	page,
	seedLibrary
}, testInfo) => {
	await seedLibrary();
	await page.goto('/');
	await markDocument(page);

	const navigation = isPhone(testInfo)
		? page.getByTestId('phone-tab-bar')
		: page.getByTestId('top-bar');
	await navigation.getByRole('link', { name: /To review/ }).click();
	await expect(page).toHaveURL(/\/to-review$/);
	await expect(page.getByRole('heading', { level: 1, name: 'To review' })).toBeAttached();

	await expect(cards(page)).toHaveCount(2);
	for (const card of await cards(page).all()) await expect(card).toContainText('To review');
	await expectSameDocument(page);
});

test('she finds a tag by typing and combines tags', async ({ page, seedLibrary }, testInfo) => {
	await seedLibrary();
	await page.goto('/');
	await markDocument(page);
	await expect(cards(page)).toHaveCount(5);

	await filterBar(page).getByRole('button', { name: /^Tags/ }).click();
	const options = isPhone(testInfo) ? page.getByRole('dialog') : page.getByRole('menu');
	const option = (name: string) =>
		isPhone(testInfo)
			? options.getByRole('button', { name, exact: true })
			: options.getByRole('menuitemcheckbox', { name, exact: true });

	await page.getByRole('searchbox', { name: 'Find a tag' }).fill('BA');
	await expect(option('baby')).toBeVisible();
	await expect(option('leaf')).toHaveCount(0);
	await option('baby').click();
	await expect(cards(page)).toHaveCount(2);
	await expect(page).toHaveURL(/\?tag=baby$/);

	await page.getByRole('searchbox', { name: 'Find a tag' }).fill('gi');
	await expect(option('baby')).toBeVisible();
	await option('gift').click();
	await expect(cards(page)).toHaveCount(1);
	await expect(cards(page).first()).toContainText('Fox');

	if (isPhone(testInfo)) await page.getByRole('button', { name: 'Done' }).click();
	else await page.keyboard.press('Escape');
	await expect(filterBar(page).getByRole('button', { name: 'baby, gift' })).toBeVisible();
	await expectSameDocument(page);
});

test('a search match in the PDF instructions says so', async ({ page, seedLibrary }) => {
	await seedLibrary();
	await page.goto('/?q=stickvlies');

	const row = rows(page);
	await expect(row).toHaveCount(1);
	await expect(row).toContainText('Autumn Leaves');
	await expect(row).toContainText(/found in PDF: “.*Stickvlies.*”/);
});
