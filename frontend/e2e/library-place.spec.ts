import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';

const PATTERN_COUNT = 130;

const cards = (page: Page) => page.getByTestId('pattern-grid').getByRole('link');
const card = (page: Page, title: string) => cards(page).filter({ hasText: title });

const scrollY = (page: Page) => page.evaluate(() => window.scrollY);

test('she comes back to the place in the library she left for a pattern', async ({
	page,
	seedBarePatterns
}) => {
	await seedBarePatterns(PATTERN_COUNT);
	await page.goto('/');
	const deepInTheList = card(page, 'Pattern 031');

	await expect(async () => {
		await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight }));
		await expect(deepInTheList).toBeAttached({ timeout: 1000 });
	}).toPass();
	await deepInTheList.scrollIntoViewIfNeeded();
	const scrolledTo = await scrollY(page);
	expect(await cards(page).count()).toBeGreaterThan(100);

	await deepInTheList.click();
	await expect(page.getByRole('heading', { level: 1, name: 'Pattern 031' })).toBeVisible();
	await page.goBack();

	await expect(deepInTheList).toBeInViewport();
	await expect.poll(() => scrollY(page)).toBeCloseTo(scrolledTo, -1);
});
