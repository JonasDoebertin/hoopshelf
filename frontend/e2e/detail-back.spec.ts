import type { Page, TestInfo } from '@playwright/test';
import { expect, test } from './fixtures';

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

const card = (page: Page, title: string) =>
	page.getByTestId('pattern-grid').getByRole('link').filter({ hasText: title });

const title = (page: Page, text: string) => page.getByRole('heading', { level: 1, name: text });

async function backToLibrary(page: Page, testInfo: TestInfo) {
	if (isPhone(testInfo)) {
		await page.getByTestId('phone-page-header').getByRole('link', { name: 'Library' }).click();
	} else {
		await page
			.getByRole('navigation', { name: 'Breadcrumb' })
			.getByRole('link', { name: 'Library' })
			.click();
	}
}

test('the back link goes back only to a library view that is behind the page', async ({
	page,
	seedBarePatterns
}, testInfo) => {
	await seedBarePatterns(2);

	await page.goto('/patterns/1');
	await expect(title(page, 'Pattern 001')).toBeVisible();
	await backToLibrary(page, testInfo);
	await expect(page).toHaveURL(/\/$/);

	await card(page, 'Pattern 001').click();
	await expect(title(page, 'Pattern 001')).toBeVisible();
	await page.goBack();
	await expect(page).toHaveURL(/\/$/);
	await page.goBack();
	await expect(page).toHaveURL(/\/patterns\/1$/);
	await expect(title(page, 'Pattern 001')).toBeVisible();

	await backToLibrary(page, testInfo);
	await expect(page).toHaveURL(/\/$/);
	await expect(card(page, 'Pattern 001')).toBeVisible();
});

test('the back link returns to the library view she came from, also after a reload', async ({
	page,
	seedBarePatterns,
	allowReload
}, testInfo) => {
	await seedBarePatterns(3);

	await page.goto('/?sort=title_desc');
	await card(page, 'Pattern 002').click();
	await expect(title(page, 'Pattern 002')).toBeVisible();
	await backToLibrary(page, testInfo);
	await expect(page).toHaveURL(/\/\?sort=title_desc$/);

	await page.goForward();
	await expect(title(page, 'Pattern 002')).toBeVisible();
	allowReload();
	await page.reload();
	await expect(title(page, 'Pattern 002')).toBeVisible();
	await backToLibrary(page, testInfo);
	await expect(page).toHaveURL(/\/\?sort=title_desc$/);
});

const scrollToCard = async (page: Page, title: string) => {
	const target = card(page, title);
	await expect(async () => {
		await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight }));
		await expect(target).toBeAttached({ timeout: 1000 });
	}).toPass();
	await target.scrollIntoViewIfNeeded();
	return target;
};

async function deletePattern(page: Page, testInfo: TestInfo, patternTitle: string) {
	if (isPhone(testInfo)) {
		await page.getByRole('button', { name: 'More actions' }).click();
		await page
			.getByRole('dialog', { name: patternTitle })
			.getByRole('button', { name: 'Delete', exact: true })
			.click();
	} else {
		await page.locator('main').getByRole('button', { name: 'Delete', exact: true }).click();
	}
	await page
		.getByRole('dialog', { name: `Delete “${patternTitle}”?` })
		.getByRole('button', { name: isPhone(testInfo) ? 'Confirm' : 'Delete pattern' })
		.click();
}

const notFound = (page: Page) => page.getByText('This pattern doesn’t exist any more.');

test('after editing, the pattern page still returns to the library view and place she came from', async ({
	page,
	seedBarePatterns,
	seedPattern
}, testInfo) => {
	test.setTimeout(120_000);
	await seedPattern('fox', { changes: { title: 'Fox', status: 'saved' } });
	await seedBarePatterns(80);

	await page.goto('/?sort=title_desc');
	const fox = await scrollToCard(page, 'Fox');
	await fox.click();
	await expect(title(page, 'Fox')).toBeVisible();
	await page.getByRole('link', { name: 'Edit' }).click();
	await expect(page).toHaveURL(/\/patterns\/1\/edit$/);
	await page.getByRole('textbox', { name: 'Title' }).fill('Fox in the forest');
	await page.getByRole('button', { name: 'Done' }).click();

	await expect(page).toHaveURL(/\/patterns\/1$/);
	await expect(title(page, 'Fox in the forest')).toBeVisible();
	await page.goBack();
	await expect(page).toHaveURL(/\/\?sort=title_desc$/);
	await expect(card(page, 'Fox in the forest')).toBeInViewport();

	await page.goForward();
	await expect(title(page, 'Fox in the forest')).toBeVisible();
	await backToLibrary(page, testInfo);
	await expect(page).toHaveURL(/\/\?sort=title_desc$/);
	await expect(card(page, 'Fox in the forest')).toBeInViewport();
});

test('the edit page without the pattern page behind it does not stay in the history', async ({
	page,
	seedPattern,
	allowReload
}) => {
	await seedPattern('fox', { changes: { title: 'Fox', status: 'saved' } });

	await page.goto('/?sort=title_desc');
	await page.goto('/patterns/1/edit');
	await page.getByRole('button', { name: 'Done' }).click();

	await expect(page).toHaveURL(/\/patterns\/1$/);
	await expect(title(page, 'Fox')).toBeVisible();
	allowReload();
	await page.goBack();
	await expect(page).toHaveURL(/\/\?sort=title_desc$/);
});

test('a deleted pattern leaves no page behind that is gone', async ({
	page,
	seedBarePatterns,
	allowReload
}, testInfo) => {
	await seedBarePatterns(3);

	await page.goto('/');
	await page.goto('/?sort=title_desc');
	await card(page, 'Pattern 002').click();
	await expect(title(page, 'Pattern 002')).toBeVisible();
	await deletePattern(page, testInfo, 'Pattern 002');

	await expect(page).toHaveURL(/\/\?sort=title_desc$/);
	await expect(card(page, 'Pattern 003')).toBeVisible();
	await expect(card(page, 'Pattern 002')).toHaveCount(0);
	allowReload();
	await page.goBack();
	await expect(page).toHaveURL(/\/$/);
	await expect(card(page, 'Pattern 001')).toBeVisible();

	await page.goto('/patterns/3');
	await expect(title(page, 'Pattern 003')).toBeVisible();
	await deletePattern(page, testInfo, 'Pattern 003');
	await expect(page).toHaveURL(/\/$/);
	await expect(card(page, 'Pattern 001')).toBeVisible();
	allowReload();
	await page.goBack();
	await expect(page).toHaveURL(/\/$/);
	await expect(notFound(page)).toHaveCount(0);
	await expect(card(page, 'Pattern 001')).toBeVisible();
});

test('a saved review leaves no review behind', async ({ page, seedPattern }, testInfo) => {
	await seedPattern('fox', { changes: { title: 'Fox' } });

	await page.goto('/to-review');
	await card(page, 'Fox').click();
	await expect(page).toHaveURL(/\/patterns\/1\/review$/);
	await page
		.getByRole('button', { name: isPhone(testInfo) ? 'Save' : 'Save to library', exact: true })
		.click();

	await expect(page).toHaveURL(/\/patterns\/1$/);
	await expect(title(page, 'Fox')).toBeVisible();
	await page.goBack();
	await expect(page).toHaveURL(/\/to-review$/);
	await page.goForward();
	await expect(page).toHaveURL(/\/patterns\/1$/);
	await expect(title(page, 'Fox')).toBeVisible();
});

test('the back link of the edit page on the phone goes back to the pattern page', async ({
	page,
	seedBarePatterns
}, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone has a back link on the edit page');
	await seedBarePatterns(2);

	await page.goto('/');
	await card(page, 'Pattern 001').click();
	await page.getByRole('link', { name: 'Edit' }).click();
	await expect(page).toHaveURL(/\/patterns\/1\/edit$/);
	await page.getByTestId('phone-page-header').getByRole('link', { name: 'Back' }).click();

	await expect(page).toHaveURL(/\/patterns\/1$/);
	await expect(title(page, 'Pattern 001')).toBeVisible();
	await page.goBack();
	await expect(page).toHaveURL(/\/$/);
});
