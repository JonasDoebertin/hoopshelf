import type { APIRequestContext, Page, TestInfo } from '@playwright/test';
import { expectNoAxeViolations, smallTargets } from './a11y';
import {
	buildSampleZip,
	expect,
	REQUEST_HEADERS,
	signInThroughApi,
	test,
	uploadThroughApi
} from './fixtures';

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

test('the sign-in page meets WCAG AA, also with a wrong password', async ({ page }) => {
	await page.goto('/');
	await expect(passwordField(page)).toBeFocused();
	await expectNoAxeViolations(page, 'sign-in');
	expect(await smallTargets(page), 'sign-in has touch targets of 44 px').toEqual([]);

	await signIn(page, 'not-the-password');
	await expect(passwordField(page)).toHaveAttribute('aria-invalid', 'true');
	await expectNoAxeViolations(page, 'sign-in with a wrong password');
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

test('the right password opens the library and stays signed in', async ({ page, allowReload }) => {
	await page.goto('/');
	const documents = countDocumentRequests(page);

	await signIn(page, PASSWORD);

	await expect(page).toHaveURL('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
	expect(documents).toEqual([]);

	allowReload();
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

/** Empties the library for the next test. The reset also ends every session. */
async function resetLibrary(request: APIRequestContext) {
	await signInThroughApi(request, PASSWORD);
	const response = await request.post('/api/testing/reset', { headers: REQUEST_HEADERS });
	expect(response.status(), await response.text()).toBe(204);
}

async function seedPattern(request: APIRequestContext, testInfo: TestInfo) {
	const zip = testInfo.outputPath('autumn_leaves.zip');
	await buildSampleZip('autumn_leaves', zip);
	await resetLibrary(request);
	await signInThroughApi(request, PASSWORD);
	return uploadThroughApi(request, zip, 'autumn_leaves.zip');
}

/**
 * Her browser loses its session cookie, which the server answers exactly as a session ended
 * by a password change on another device: `401 sign_in_required`.
 */
async function endSession(page: Page) {
	await page.context().clearCookies();
}

function storedPatternChange(page: Page) {
	return page.waitForResponse(
		(response) =>
			/\/api\/patterns\/\d+$/.test(response.url()) &&
			response.request().method() === 'PATCH' &&
			response.ok()
	);
}

test.describe('a session that ends while she works', () => {
	test.describe.configure({ timeout: 120_000 });

	test.afterEach(async ({ page }) => {
		await resetLibrary(page.request);
	});

	test('an edit leads through the sign-in back to the editor and keeps the edit', async ({
		page,
		allowReload
	}, testInfo) => {
		const patternId = await seedPattern(page.request, testInfo);
		const review = `/patterns/${patternId}/review`;
		await page.goto(review);
		await expect(page.getByRole('heading', { level: 1, name: 'Review new pattern' })).toBeVisible();
		const title = page.getByRole('textbox', { name: 'Title' });

		await endSession(page);
		await title.fill('Autumn Leaves');

		await expect(page).toHaveURL(`/sign-in?next=${review}`);
		const stored = storedPatternChange(page);
		await signIn(page, PASSWORD);

		await expect(page).toHaveURL(review);
		await expect(title).toHaveValue('Autumn Leaves');
		await stored;
		allowReload();
		await page.reload();
		await expect(title).toHaveValue('Autumn Leaves');
	});

	test('an edit waits through a reload of the sign-in page', async ({
		page,
		allowReload
	}, testInfo) => {
		const patternId = await seedPattern(page.request, testInfo);
		const review = `/patterns/${patternId}/review`;
		await page.goto(review);
		await expect(page.getByRole('heading', { level: 1, name: 'Review new pattern' })).toBeVisible();
		const title = page.getByRole('textbox', { name: 'Title' });

		await endSession(page);
		await title.fill('Autumn Leaves');
		await expect(page).toHaveURL(`/sign-in?next=${review}`);
		allowReload();
		await page.reload();
		const stored = storedPatternChange(page);
		await signIn(page, PASSWORD);

		await expect(page).toHaveURL(review);
		await expect(title).toHaveValue('Autumn Leaves');
		await stored;
	});

	test('leaving the editor with an edit leads through the sign-in back to the editor', async ({
		page
	}, testInfo) => {
		const patternId = await seedPattern(page.request, testInfo);
		const review = `/patterns/${patternId}/review`;
		await page.goto(review);
		await expect(page.getByRole('heading', { level: 1, name: 'Review new pattern' })).toBeVisible();
		const title = page.getByRole('textbox', { name: 'Title' });

		await endSession(page);
		await title.fill('Autumn Leaves');
		await page.getByTestId('phone-page-header').getByRole('link', { name: 'Back' }).click();

		await expect(page).toHaveURL(`/sign-in?next=${review}`);
		await signIn(page, PASSWORD);

		await expect(page).toHaveURL(review);
		await expect(title).toHaveValue('Autumn Leaves');
	});

	test('a change in the settings leads through the sign-in back to the settings', async ({
		page
	}) => {
		await resetLibrary(page.request);
		await signInThroughApi(page.request, PASSWORD);
		await page.goto('/settings/language');
		await expect(page.getByRole('radio', { name: 'English' })).toBeChecked();

		await endSession(page);
		await page.getByRole('radio', { name: 'Deutsch' }).check();

		await expect(page).toHaveURL('/sign-in?next=/settings/language');
		await signIn(page, PASSWORD);

		await expect(page).toHaveURL('/settings/language');
		await expect(page.getByRole('radio', { name: 'English' })).toBeChecked();
	});

	test('opening the settings leads through the sign-in to the settings', async ({ page }) => {
		await resetLibrary(page.request);
		await signInThroughApi(page.request, PASSWORD);
		await page.goto('/');
		await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();

		await endSession(page);
		await page.getByTestId('phone-tab-bar').getByRole('link', { name: 'Settings' }).click();

		await expect(page).toHaveURL('/sign-in?next=/settings');
		await signIn(page, PASSWORD);

		await expect(page).toHaveURL('/settings');
	});
});
