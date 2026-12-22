import { expect, test } from './fixtures';

test('a client route opened directly is handled by the app router', async ({ page }) => {
	const response = await page.goto('/patterns/1');
	expect(response?.status()).toBe(200);
	await expect(
		page.getByRole('heading', { level: 1, name: 'This pattern doesn’t exist any more.' })
	).toBeVisible();
	await expect(page.getByRole('link', { name: 'Library', exact: true })).toBeVisible();
});
