import type { APIRequestContext, Page, TestInfo } from '@playwright/test';
import { expectNoAxeViolations, smallTargets } from './a11y';
import { expect, REQUEST_HEADERS, test } from './fixtures';

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';
const isTouch = (testInfo: TestInfo) => testInfo.project.name !== 'laptop';

async function runningVersion(request: APIRequestContext): Promise<string> {
	const response = await request.get('/api/about');
	expect(response.status(), await response.text()).toBe(200);
	return ((await response.json()) as { version: string }).version;
}

async function chooseLatestRelease(
	request: APIRequestContext,
	release: { tag_name: string } | { status: number }
) {
	const response = await request.put('/api/testing/latest-release', {
		headers: REQUEST_HEADERS,
		data: release
	});
	expect(response.status(), await response.text()).toBe(204);
}

async function setUpdateCheck(request: APIRequestContext, enabled: boolean) {
	const response = await request.patch('/api/settings', {
		headers: REQUEST_HEADERS,
		data: { update_check_enabled: enabled }
	});
	expect(response.status(), await response.text()).toBe(200);
}

async function openAbout(page: Page) {
	await page.goto('/settings/about');
	await expect(page.getByRole('region', { name: 'About' })).toBeVisible();
}

async function expectAccessible(page: Page, testInfo: TestInfo, screen: string) {
	await expectNoAxeViolations(page, screen);
	if (isTouch(testInfo)) {
		expect.soft(await smallTargets(page), `${screen} has touch targets of 44 px`).toEqual([]);
	}
}

test('about shows the version and that it is up to date', async ({ page, request }, testInfo) => {
	const version = await runningVersion(request);
	await openAbout(page);

	const about = page.getByRole('region', { name: 'About' });
	await expect(about.getByText(version, { exact: true })).toBeVisible();
	await expect(about.getByRole('link', { name: 'Jonas Döbertin' })).toHaveAttribute(
		'href',
		'https://dieserjonas.dev/'
	);
	await expect(
		about.getByRole('link', { name: 'github.com/JonasDoebertin/hoopshelf' })
	).toHaveAttribute('href', 'https://github.com/JonasDoebertin/hoopshelf');
	await expect(about.getByRole('link', { name: 'MIT' })).toBeVisible();
	await expect(about.getByText('You’re on the latest version')).toBeVisible();
	await expect(about.getByText('Checked just now')).toBeVisible();
	await expect(
		about.getByRole('link', { name: /^Open-source libraries \d+ libraries$/ })
	).toBeVisible();
	await expectAccessible(page, testInfo, 'about');
});

test('about shows an available update', async ({ page, request }, testInfo) => {
	const version = await runningVersion(request);
	await chooseLatestRelease(request, { tag_name: 'v99.0.0' });
	await openAbout(page);

	const about = page.getByRole('region', { name: 'About' });
	await expect(about.getByText('Hoopshelf 99.0.0 is available')).toBeVisible();
	await expect(
		about.getByText(`You’re on ${version}. Pull the new image, or use Check for Updates on Unraid.`)
	).toBeVisible();
	await expect(about.getByRole('link', { name: 'Release notes' })).toHaveAttribute(
		'href',
		'https://github.com/JonasDoebertin/hoopshelf/releases/tag/v99.0.0'
	);
	await expectAccessible(page, testInfo, 'about with an update');
});

test('the phone menu marks an available update', async ({ page, request }, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone has the settings menu');
	await chooseLatestRelease(request, { tag_name: 'v99.0.0' });
	await page.goto('/settings');

	await expect(page.getByRole('link', { name: /^About .*Update available$/ })).toBeVisible();
});

test('failed check offers try again', async ({ page, request }, testInfo) => {
	const version = await runningVersion(request);
	await chooseLatestRelease(request, { status: 503 });
	await openAbout(page);

	const about = page.getByRole('region', { name: 'About' });
	await expect(about.getByText('Couldn’t reach GitHub to check for updates')).toBeVisible();
	await expectAccessible(page, testInfo, 'about with a failed check');

	await chooseLatestRelease(request, { tag_name: `v${version}` });
	const reset = await request.post('/api/testing/reset', { headers: REQUEST_HEADERS });
	expect(reset.status(), await reset.text()).toBe(204);
	await chooseLatestRelease(request, { tag_name: `v${version}` });
	await about.getByRole('button', { name: 'Try again' }).click();

	await expect(about.getByText('You’re on the latest version')).toBeVisible();
});

test('switching the check off', async ({ page, request, allowReload }) => {
	try {
		await openAbout(page);
		const about = page.getByRole('region', { name: 'About' });
		await expect(about.getByText('You’re on the latest version')).toBeVisible();

		const settingSaved = page.waitForResponse(
			(response) =>
				response.url().endsWith('/api/settings') && response.request().method() === 'PATCH'
		);
		await about.getByRole('switch', { name: 'Check for updates' }).uncheck();
		expect((await settingSaved).ok()).toBe(true);
		await expect(about.getByText('Update check is off')).toBeVisible();

		allowReload();
		await page.reload();
		await expect(about.getByRole('switch', { name: 'Check for updates' })).not.toBeChecked();
		await expect(about.getByText('Update check is off')).toBeVisible();
	} finally {
		await setUpdateCheck(request, true);
	}
});

async function openLicenses(page: Page) {
	await openAbout(page);
	await page
		.getByRole('region', { name: 'About' })
		.getByRole('link', { name: /^Open-source libraries/ })
		.click();
	await expect(page.getByRole('heading', { name: /^Interface/ })).toBeVisible();
}

test('license list opens from about', async ({ page }, testInfo) => {
	await openLicenses(page);
	await expectAccessible(page, testInfo, 'license list');

	const svelte = page.getByRole('link', { name: /^svelte \d/ });
	await expect(svelte).toBeVisible();
	await expect(svelte.getByText(/^\d+\.\d+\.\d+/)).toHaveCSS('font-family', /Plex Mono/);
	await svelte.click();

	await expect(page.getByText('Permission is hereby granted').first()).toBeVisible();
	await expect(
		page.getByRole('heading', { name: 'svelte', level: isPhone(testInfo) ? 1 : 2 })
	).toBeVisible();
	await expectAccessible(page, testInfo, 'license text');
});

test('own license opens from the license fact', async ({ page }) => {
	await openAbout(page);
	await page.getByRole('region', { name: 'About' }).getByRole('link', { name: 'MIT' }).click();

	await expect(page).toHaveURL(/\/settings\/licenses\/0$/);
	await expect(page.getByText('MIT License').first()).toBeVisible();
});

test('license dialog follows the URL', async ({ page }, testInfo) => {
	test.skip(isPhone(testInfo), 'The phone shows pages, not a dialog');
	await page.goto('/settings/licenses');
	await page.getByRole('link', { name: /^fastapi \d/ }).click();

	const dialog = page.getByRole('dialog');
	await expect(dialog.getByRole('heading', { name: 'fastapi' })).toBeVisible();
	await expect(page.getByRole('navigation', { name: 'Settings sections' })).toBeVisible();

	await page.goBack();
	await expect(page).toHaveURL(/\/settings\/licenses$/);
	await expect(dialog.getByRole('heading', { name: 'Open-source libraries' })).toBeVisible();

	await page.goto('/settings/licenses/1');
	await expect(dialog.getByRole('heading', { level: 2 })).toBeVisible();
	await expect(dialog.getByRole('link', { name: 'Back to the libraries' })).toHaveAttribute(
		'href',
		'/settings/licenses'
	);

	await page.keyboard.press('Escape');
	await expect(page).toHaveURL(/\/settings\/about$/);
	await expect(dialog).toBeHidden();
	await expect(page.getByRole('region', { name: 'About' })).toBeVisible();

	await page.goto('/settings/licenses/99999');
	await expect(dialog.getByText('This license could not be found.')).toBeVisible();
	await expect(dialog.getByRole('link', { name: 'Back to the libraries' })).toBeVisible();
});

test('closing the license dialog does not leave it in the history', async ({ page }, testInfo) => {
	test.skip(isPhone(testInfo), 'The phone shows pages, not a dialog');
	await page.goto('/settings/about');
	await page.getByRole('link', { name: /Open-source libraries/ }).click();
	await expect(page.getByRole('dialog')).toBeVisible();

	await page.keyboard.press('Escape');
	await expect(page).toHaveURL(/\/settings\/about$/);

	await page.goBack();
	await expect(page).not.toHaveURL(/\/settings\/licenses/);
	await expect(page.getByRole('dialog')).toBeHidden();
});

test('license dialog closes with the button', async ({ page }, testInfo) => {
	test.skip(isPhone(testInfo), 'The phone shows pages, not a dialog');
	await page.goto('/settings/licenses');
	await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();

	await expect(page).toHaveURL(/\/settings\/about$/);
	await expect(page.getByRole('dialog')).toBeHidden();
});

test('phone shows the license pages with a way back', async ({ page }, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone shows pages');
	await page.goto('/settings/licenses/99999');
	await expect(page.getByText('This license could not be found.')).toBeVisible();

	await page.getByTestId('phone-page-header').getByRole('link', { name: 'Back' }).click();
	await expect(page.getByRole('heading', { name: /^Interface/ })).toBeVisible();
	await page.getByTestId('phone-page-header').getByRole('link', { name: 'Back' }).click();
	await expect(page).toHaveURL(/\/settings\/about$/);
});
