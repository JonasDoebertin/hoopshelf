import { expect, test } from '@playwright/test';

test('a client route opened directly is handled by the app router', async ({ page }) => {
	const response = await page.goto('/patterns/1');
	expect(response?.status()).toBe(200);
	await expect(page.getByRole('heading', { name: '404' })).toBeVisible();
	await expect(page.getByText('Not Found')).toBeVisible();
	await expect(page.getByRole('link', { name: 'Library' })).toBeVisible();
});
