import { expect, test } from './fixtures';

test('a client route opened directly is handled by the app router', async ({ page }) => {
	const response = await page.goto('/patterns/1');
	expect(response?.status()).toBe(200);
	await expect(
		page.getByRole('heading', { level: 1, name: 'This pattern doesn’t exist any more.' })
	).toBeVisible();
	await expect(page.getByRole('link', { name: 'Library', exact: true })).toBeVisible();
});

test('the logo in the header leads to the library', async ({ page, seedPattern }, testInfo) => {
	const isPhone = testInfo.project.name === 'phone';
	const patternId = await seedPattern('fox', { changes: { title: 'Little Fox', status: 'saved' } });
	const header = page.getByTestId(isPhone ? 'phone-header' : 'top-bar');
	const logo = header.getByRole('link', { name: 'Hoopshelf, start page' });

	const pages = isPhone ? ['/settings'] : ['/settings', `/patterns/${patternId}`];
	for (const path of pages) {
		await test.step(path, async () => {
			await page.goto(path);
			await logo.click();
			await expect(page).toHaveURL(/\/$/);
			await expect(page.getByTestId('pattern-grid').getByText('Little Fox')).toBeVisible();
		});
	}
});
