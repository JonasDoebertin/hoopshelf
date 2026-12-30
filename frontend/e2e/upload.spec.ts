import { readFile } from 'node:fs/promises';
import { basename } from 'node:path';
import type { Page, TestInfo } from '@playwright/test';
import { expect, reviewNowLink, test } from './fixtures';

const PATTERN_TITLE = 'Herbstblätter – Autumn Leaves Set';

test.describe.configure({ mode: 'serial', timeout: 90_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

async function chooseZip(page: Page, testInfo: TestInfo, file: string) {
	const chooser = page.waitForEvent('filechooser');
	if (isPhone(testInfo)) {
		await page.getByTestId('phone-tab-bar').getByRole('link', { name: 'Upload' }).click();
		await expect(page).toHaveURL(/\/upload$/);
		await expect(page.getByRole('heading', { name: 'Add patterns' })).toBeVisible();
		await expect(
			page.getByText('Pick the ZIPs you just downloaded. They’re usually in Files → Downloads.')
		).toBeVisible();
		await page.getByRole('button', { name: 'Choose ZIP files' }).click();
	} else {
		await page.getByTestId('top-bar').getByRole('button', { name: 'Upload' }).click();
	}
	await (await chooser).setFiles(file);
}

async function expectProgressThenReady(page: Page, testInfo: TestInfo) {
	await page.getByText('Unpacking', { exact: true }).waitFor();
	if (isPhone(testInfo)) {
		await expect(page.getByRole('heading', { name: 'Adding your pattern' })).toBeVisible();
		await expect(
			page.getByText(
				'You can leave this screen. The upload keeps going and shows up under To review.'
			)
		).toBeVisible();
	}
	await expect(page.getByText('Ready to review')).toBeVisible({ timeout: 30_000 });
	await expect(page.getByText('6 designs · 4 formats')).toBeVisible();
}

async function expectReviewOf(page: Page, title: string) {
	await expect(page.getByRole('heading', { level: 1, name: 'Review new pattern' })).toBeVisible();
	const titleField = page.getByRole('textbox', { name: 'Title' });
	await expect(titleField).toBeVisible();
	await expect(titleField).toHaveValue(title);
}

async function markDocument(page: Page) {
	await page.evaluate(() => {
		(window as unknown as { sameDocument: boolean }).sameDocument = true;
	});
}

async function expectSameDocument(page: Page) {
	expect(
		await page.evaluate(() => (window as unknown as { sameDocument?: boolean }).sameDocument)
	).toBe(true);
}

test('an uploaded ZIP waits under To review and a second upload is refused', async ({
	page,
	sampleZip
}, testInfo) => {
	const zip = await sampleZip('autumn_leaves');
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();

	await chooseZip(page, testInfo, zip);
	await expectProgressThenReady(page, testInfo);
	if (isPhone(testInfo)) await expect(page.getByText('Keeps it under To review')).toBeVisible();
	await page.getByRole('button', { name: 'Later' }).click();

	await expect(page).toHaveURL(/\/$/);
	await expect(page.getByRole('heading', { name: 'Nothing in your library yet' })).toBeVisible();
	await page.getByRole('main').getByRole('link', { name: 'Review now' }).click();
	await expect(page).toHaveURL(/\/to-review$/);
	const cards = page.getByTestId('pattern-grid').getByRole('link');
	await expect(cards).toHaveCount(1);
	await expect(cards.first()).toContainText(PATTERN_TITLE);
	if (!isPhone(testInfo)) {
		await expect(
			page.getByTestId('top-bar').getByRole('link', { name: 'To review 1' })
		).toBeVisible();
	}

	await chooseZip(page, testInfo, zip);
	await expect(page.getByText('You already have this pattern')).toBeVisible();
	if (isPhone(testInfo)) {
		await expect(page.getByRole('heading', { name: 'Checking your pattern' })).toBeVisible();
		const check = page.getByRole('listitem').filter({ hasText: 'Checking for duplicates' });
		await expect(check.getByText('Same ZIP found')).toBeVisible();
		await expect(page.getByRole('button', { name: 'Close' })).toBeVisible();
	}
	await markDocument(page);
	await page.getByRole('link', { name: 'Open existing pattern' }).click();

	await expect(page).toHaveURL(/\/patterns\/1\/review$/);
	await expectReviewOf(page, PATTERN_TITLE);
	await expectSameDocument(page);
});

test('Review now opens the review without loading the page again', async ({
	page,
	sampleZip
}, testInfo) => {
	const zip = await sampleZip('autumn_leaves');
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();

	await chooseZip(page, testInfo, zip);
	await expectProgressThenReady(page, testInfo);
	await markDocument(page);
	await reviewNowLink(page).click();

	await expect(page).toHaveURL(/\/patterns\/1\/review$/);
	await expectReviewOf(page, PATTERN_TITLE);
	await expectSameDocument(page);
	await expect(page.getByText('Ready to review')).toBeHidden();
});

test('a ZIP dropped on the window is uploaded', async ({ page, sampleZip }, testInfo) => {
	test.skip(testInfo.project.name !== 'laptop', 'Dropping files is a laptop feature');
	const zip = await sampleZip('autumn_leaves');
	await page.goto('/');
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();

	const dataTransfer = await page.evaluateHandle(
		({ name, base64 }) => {
			const bytes = Uint8Array.from(atob(base64), (character) => character.charCodeAt(0));
			const transfer = new DataTransfer();
			transfer.items.add(new File([bytes], name, { type: 'application/zip' }));
			return transfer;
		},
		{ name: basename(zip), base64: (await readFile(zip)).toString('base64') }
	);
	await page.dispatchEvent('body', 'dragenter', { dataTransfer });
	await expect(page.getByText('Drop to add to your library')).toBeVisible();
	await page.dispatchEvent('body', 'drop', { dataTransfer });

	await expect(page.getByText('Drop to add to your library')).toBeHidden();
	await expectProgressThenReady(page, testInfo);
});

test('the upload screen belongs to the phone', async ({ page }, testInfo) => {
	test.skip(isPhone(testInfo), 'The phone keeps its upload screen');
	await page.goto('/upload');

	await expect(page).toHaveURL(/\/$/);
	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
});
