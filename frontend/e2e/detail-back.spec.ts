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
	seedBarePatterns
}, testInfo) => {
	await seedBarePatterns(3);

	await page.goto('/?sort=title_desc');
	await card(page, 'Pattern 002').click();
	await expect(title(page, 'Pattern 002')).toBeVisible();
	await backToLibrary(page, testInfo);
	await expect(page).toHaveURL(/\/\?sort=title_desc$/);

	await page.goForward();
	await expect(title(page, 'Pattern 002')).toBeVisible();
	await page.reload();
	await expect(title(page, 'Pattern 002')).toBeVisible();
	await backToLibrary(page, testInfo);
	await expect(page).toHaveURL(/\/\?sort=title_desc$/);
});
