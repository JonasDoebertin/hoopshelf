import { expect, test } from './fixtures';

test('the component gallery is not part of a production build', async ({ page }) => {
	await page.goto('/dev/components');
	await expect(
		page.getByRole('heading', { level: 1, name: 'We could not find what you were looking for.' })
	).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Component Library' })).not.toBeVisible();
});
