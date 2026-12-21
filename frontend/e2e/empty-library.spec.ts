import { expect, test } from './fixtures';

const isPhone = (projectName: string) => projectName === 'phone';

test('the empty library invites the first upload', async ({ page, baseURL }, testInfo) => {
	const requestedUrls: string[] = [];
	page.on('request', (request) => requestedUrls.push(request.url()));

	await page.goto('/');

	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
	await expect(
		page.getByText(
			'Upload a pattern ZIP from a shop. Hoopshelf sorts the files and draws a preview of each design.'
		)
	).toBeVisible();
	const dropHint = page.getByText('You can also drop a ZIP anywhere in this window.');
	if (testInfo.project.name === 'laptop') {
		await expect(dropHint).toBeVisible();
	} else {
		await expect(dropHint).toBeHidden();
	}
	expect(requestedUrls.filter((url) => !url.startsWith(`${baseURL}/`))).toEqual([]);
});

test('the first upload starts where the screen size expects it', async ({ page }, testInfo) => {
	await page.goto('/');

	if (isPhone(testInfo.project.name)) {
		await page.getByRole('link', { name: 'Upload your first pattern' }).click();
		await expect(page).toHaveURL(/\/upload$/);
		await expect(page.getByRole('heading', { name: 'Add a pattern' })).toBeVisible();
	} else {
		const chooser = page.waitForEvent('filechooser');
		await page.getByRole('button', { name: 'Upload your first pattern' }).click();
		expect((await chooser).isMultiple()).toBe(false);
		await expect(page).toHaveURL(/\/$/);
	}
});

test('the navigation fits the screen size', async ({ page }, testInfo) => {
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();

	const topBar = page.getByTestId('top-bar');
	const phoneHeader = page.getByTestId('phone-header');
	const phoneTabBar = page.getByTestId('phone-tab-bar');
	if (isPhone(testInfo.project.name)) {
		await expect(phoneHeader).toBeVisible();
		await expect(phoneTabBar).toBeVisible();
		await expect(topBar).toBeHidden();
	} else {
		await expect(topBar).toBeVisible();
		await expect(phoneHeader).toBeHidden();
		await expect(phoneTabBar).toBeHidden();
	}
	await expect(page.getByRole('link', { name: 'Library' })).toHaveAttribute('aria-current', 'page');
});

test('opening the settings needs no full page load', async ({ page }) => {
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();

	const documentRequests: string[] = [];
	page.on('request', (request) => {
		if (request.resourceType() === 'document') documentRequests.push(request.url());
	});
	await page.getByRole('link', { name: 'Settings' }).click();

	await expect(page).toHaveURL(/\/settings$/);
	await expect(page.getByRole('heading', { name: 'Settings' })).toBeVisible();
	expect(documentRequests).toEqual([]);
});
