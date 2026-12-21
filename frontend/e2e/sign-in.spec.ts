import { expect, type Page, test } from '@playwright/test';

const PASSWORD = 'test-password';

function passwordField(page: Page) {
	return page.getByLabel('Password', { exact: true });
}

async function signIn(page: Page, password: string) {
	await passwordField(page).fill(password);
	await page.getByRole('button', { name: 'Open library' }).click();
}

function countDocumentRequests(page: Page) {
	const documents: string[] = [];
	page.on('request', (request) => {
		if (request.resourceType() === 'document') documents.push(request.url());
	});
	return documents;
}

test('the library asks for the password first', async ({ page }) => {
	await page.goto('/');

	await expect(page).toHaveURL('/sign-in?next=/');
	await expect(page.getByRole('heading', { name: 'Hoopshelf' })).toBeVisible();
	await expect(page.getByText('Enter the password.')).toBeVisible();
	await expect(passwordField(page)).toBeFocused();
	await expect(
		page.getByText('Forgot it? The password is set in your Docker setup (HOOPSHELF_PASSWORD).')
	).toBeVisible();
	await expect(page.getByRole('navigation')).toHaveCount(0);
});

test('a wrong password says so and keeps the field focused', async ({ page }) => {
	await page.goto('/');

	await passwordField(page).fill('not-the-password');
	await passwordField(page).press('Enter');

	await expect(page.getByText('That password didn’t match. Try again.')).toBeVisible();
	await expect(passwordField(page)).toBeFocused();
	await expect(passwordField(page)).toHaveAttribute('aria-invalid', 'true');
	await expect(page).toHaveURL('/sign-in?next=/');
});

test('the right password opens the library and stays signed in', async ({ page }) => {
	await page.goto('/');
	const documents = countDocumentRequests(page);

	await signIn(page, PASSWORD);

	await expect(page).toHaveURL('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
	expect(documents).toEqual([]);

	await page.reload();
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
	await expect(page).toHaveURL('/');
});

test('signing in leads back to the page she opened', async ({ page }) => {
	await page.goto('/patterns/1/review');
	await expect(page).toHaveURL('/sign-in?next=/patterns/1/review');

	await signIn(page, PASSWORD);

	await expect(page).toHaveURL('/patterns/1/review');
	await page.goBack();
	await expect(page).toHaveURL('about:blank');
});

test('signing in never leaves the app', async ({ page }) => {
	await page.goto('/sign-in?next=//evil.example');

	await signIn(page, PASSWORD);

	await expect(page).toHaveURL('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
});

test('a page that does not exist opens the library after signing in', async ({ page }) => {
	await page.goto('/settings/bogus');
	await expect(page).toHaveURL('/sign-in?next=/settings/bogus');

	await signIn(page, PASSWORD);

	await expect(page).toHaveURL('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
});

test('the sign-in page sends a signed-in browser on', async ({ page }) => {
	await page.goto('/');
	await signIn(page, PASSWORD);
	await expect(page).toHaveURL('/');

	await page.goto('/sign-in?next=/settings');

	await expect(page).toHaveURL('/settings');
});

test('the settings show the password from Docker as locked', async ({ page }) => {
	await page.goto('/settings/password');
	await signIn(page, PASSWORD);

	await expect(page).toHaveURL('/settings/password');
	await expect(
		page.getByText('Set by HOOPSHELF_PASSWORD in your Docker setup. Change it there.')
	).toBeVisible();
	await expect(page.getByRole('button', { name: 'Remove password' })).toHaveCount(0);
});
