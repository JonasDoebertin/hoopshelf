import { expect, test } from '@playwright/test';

test('the app shows its name and the backend version', async ({ page }) => {
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'Hoopshelf' })).toBeVisible();
	await expect(page.getByText(/^Version \S+/)).toBeVisible();
});

test('a client route opened directly is handled by the app router', async ({ page }) => {
	const response = await page.goto('/patterns/1');
	expect(response?.status()).toBe(200);
	await expect(page.getByRole('heading', { name: '404' })).toBeVisible();
	await expect(page.getByText('Not Found')).toBeVisible();
});
