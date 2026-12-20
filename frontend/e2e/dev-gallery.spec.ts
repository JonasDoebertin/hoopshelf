import { expect, test } from '@playwright/test';

test('the component gallery is not part of a production build', async ({ page }) => {
	await page.goto('/dev/components');
	await expect(page.getByRole('heading', { name: '404' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Component Library' })).not.toBeVisible();
});
