import type { Page, Route, TestInfo } from '@playwright/test';
import { expect, REQUEST_HEADERS, test } from './fixtures';

test.describe.configure({ timeout: 120_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

const SLOW_RESPONSE_MS = 1000;
const PATTERN_TITLE = 'Little Fox';
const LOAD_FAILED = 'Couldn’t load this. Check the connection to your server.';

const LIST_REQUEST = /\/api\/patterns(\?.*)?$/;
const DETAIL_REQUEST = /\/api\/patterns\/\d+$/;
const SUMMARY_REQUEST = /\/api\/library\/summary$/;
const UPLOAD_REQUEST = /\/api\/uploads\?filename=/;
const FAKE_JOB_ID = 'f00dfeedf00dfeedf00dfeedf00dfeed';
const FAKE_JOB_REQUEST = new RegExp(`/api/uploads/${FAKE_JOB_ID}$`);

const cards = (page: Page) => page.getByTestId('pattern-grid').getByRole('link');

async function seedSavedPattern(
	seedPattern: (scenario: string, options?: object) => Promise<number>
) {
	return seedPattern('fox', { changes: { title: PATTERN_TITLE, status: 'saved' } });
}

function slowly(page: Page, url: RegExp) {
	return page.route(url, async (route) => {
		await new Promise((settle) => setTimeout(settle, SLOW_RESPONSE_MS));
		await route.fallback();
	});
}

/** Answers the first request with 503, as a server behind a proxy that is restarting. */
async function failOnce(page: Page, url: RegExp) {
	let failed = false;
	await page.route(url, async (route) => {
		if (failed || route.request().method() !== 'GET') return route.fallback();
		failed = true;
		await route.fulfill({ status: 503, body: 'Service unavailable' });
	});
}

async function openLibraryLink(page: Page, testInfo: TestInfo) {
	const navigation = isPhone(testInfo)
		? page.getByTestId('phone-tab-bar')
		: page.getByTestId('top-bar');
	await navigation.getByRole('link', { name: 'Library' }).click();
}

test('the library shows skeleton cards while its patterns load', async ({
	page,
	seedPattern
}, testInfo) => {
	await seedSavedPattern(seedPattern);
	await slowly(page, LIST_REQUEST);

	await page.goto('/');
	await expect(page.locator('.skeleton-card').first()).toBeVisible();
	await expect(cards(page).filter({ hasText: PATTERN_TITLE })).toBeVisible();
	await expect(page.locator('.skeleton-card')).toHaveCount(0);

	await page.goto('/settings');
	await openLibraryLink(page, testInfo);
	await expect(page.locator('.skeleton-card').first()).toBeVisible();
	await expect(cards(page).filter({ hasText: PATTERN_TITLE })).toBeVisible();
});

test('the pattern page shows a skeleton while it loads', async ({ page, seedPattern }) => {
	await seedSavedPattern(seedPattern);
	await page.goto('/');
	await expect(cards(page)).toHaveCount(1);
	await slowly(page, DETAIL_REQUEST);

	await cards(page).first().click();

	await expect(page.getByTestId('pattern-page-skeleton')).toBeVisible();
	await expect(page.getByRole('heading', { level: 1, name: PATTERN_TITLE })).toBeVisible();
	await expect(page.getByTestId('pattern-page-skeleton')).toBeHidden();
});

test('the phone navigation stays usable while a pattern page loads', async ({
	page,
	seedPattern
}, testInfo) => {
	test.skip(!isPhone(testInfo), 'only the phone has a tab bar');
	await seedSavedPattern(seedPattern);
	await page.goto('/');
	await expect(cards(page)).toHaveCount(1);
	await slowly(page, DETAIL_REQUEST);

	await cards(page).first().click();
	await expect(page.getByTestId('pattern-page-skeleton')).toBeVisible();
	await page.getByTestId('phone-tab-bar').getByRole('link', { name: 'Settings' }).click();

	await expect(page).toHaveURL(/\/settings$/);
});

test('the phone skeleton covers the whole page it leaves when that page has no bars', async ({
	page,
	seedPattern
}, testInfo) => {
	test.skip(!isPhone(testInfo), 'only the phone leaves room for its bars');
	const patternId = await seedSavedPattern(seedPattern);
	await page.goto(`/patterns/${patternId}`);
	await page.getByRole('link', { name: 'Edit' }).click();
	await expect(page).toHaveURL(`/patterns/${patternId}/edit`);
	await slowly(page, DETAIL_REQUEST);

	await page.goBack();

	const skeleton = page.getByTestId('pattern-page-skeleton');
	await expect(skeleton).toBeVisible();
	const covered = await skeleton.boundingBox();
	expect(covered).toMatchObject({ y: 0, height: page.viewportSize()?.height });
});

test('a list that fails to load offers to try again', async ({ page, seedPattern }) => {
	await seedSavedPattern(seedPattern);
	await failOnce(page, LIST_REQUEST);

	await page.goto('/');

	const banner = page.getByRole('alert').filter({ hasText: LOAD_FAILED });
	await expect(banner).toBeVisible();
	await banner.getByRole('button', { name: 'Try again' }).click();
	await expect(cards(page).filter({ hasText: PATTERN_TITLE })).toBeVisible();
	await expect(banner).toBeHidden();
});

test('the library still shows its patterns when the summary fails', async ({
	page,
	seedPattern
}) => {
	await seedSavedPattern(seedPattern);
	await page.route(SUMMARY_REQUEST, (route) =>
		route.fulfill({ status: 503, body: 'Service unavailable' })
	);

	await page.goto('/');

	await expect(cards(page).filter({ hasText: PATTERN_TITLE })).toBeVisible();
});

test('an empty library still invites the first upload when the summary fails', async ({ page }) => {
	await page.route(SUMMARY_REQUEST, (route) =>
		route.fulfill({ status: 503, body: 'Service unavailable' })
	);

	await page.goto('/');

	await expect(page.getByRole('heading', { name: 'No patterns yet' })).toBeVisible();
});

test('an unknown pattern leads back to the library', async ({ page, seedPattern }) => {
	await seedSavedPattern(seedPattern);
	await page.goto('/patterns/999');

	await expect(
		page.getByRole('heading', { level: 1, name: 'This pattern doesn’t exist any more.' })
	).toBeVisible();
	await page.getByRole('link', { name: 'Back to the library' }).click();

	await expect(page).toHaveURL(/\/$/);
	await expect(cards(page).filter({ hasText: PATTERN_TITLE })).toBeVisible();
});

test('a pattern that fails to load offers to try again', async ({ page, seedPattern }) => {
	const patternId = await seedSavedPattern(seedPattern);
	await failOnce(page, DETAIL_REQUEST);

	await page.goto(`/patterns/${patternId}`);

	const banner = page.getByRole('alert').filter({ hasText: LOAD_FAILED });
	await expect(banner).toBeVisible();
	await banner.getByRole('button', { name: 'Try again' }).click();
	await expect(page.getByRole('heading', { level: 1, name: PATTERN_TITLE })).toBeVisible();
});

type UploadFailureCase = {
	code: string;
	params?: Record<string, unknown>;
	/** The job made a pattern before it failed. */
	patternId?: number;
	text: string;
};

/** Codes the server answers the upload request itself with. */
const REFUSED_UPLOADS: (UploadFailureCase & { status: number })[] = [
	{ code: 'not_a_zip', status: 400, text: 'This file is not a ZIP.' },
	{ code: 'empty_upload', status: 400, text: 'This file is empty.' },
	{
		code: 'upload_too_large',
		status: 413,
		params: { max_mb: 500 },
		text: 'This ZIP is larger than 500 MB.'
	}
];

const TOO_LARGE_TO_UNPACK = 'This ZIP is too large to unpack safely. Nothing was added.';
const PROCESSING_FAILED = 'Something went wrong while processing this ZIP. Nothing was added.';

/** Codes a job fails with while it processes the ZIP. */
const FAILED_JOBS: UploadFailureCase[] = [
	{ code: 'damaged_zip', text: 'This ZIP is damaged and can’t be unpacked.' },
	{ code: 'encrypted_zip', text: 'This ZIP is password-protected. Hoopshelf can’t open it.' },
	{
		code: 'unsafe_path',
		text: 'This ZIP contains file paths that point outside the archive. Nothing was added.'
	},
	{
		code: 'unsupported_compression',
		text: 'This ZIP uses a compression method Hoopshelf can’t unpack.'
	},
	{ code: 'too_many_files', text: TOO_LARGE_TO_UNPACK },
	{ code: 'file_too_large', text: TOO_LARGE_TO_UNPACK },
	{ code: 'unpacked_too_large', text: TOO_LARGE_TO_UNPACK },
	{ code: 'suspicious_compression', text: TOO_LARGE_TO_UNPACK },
	{ code: 'timed_out', text: PROCESSING_FAILED },
	{ code: 'internal_error', text: PROCESSING_FAILED },
	{
		code: 'internal_error',
		patternId: 7,
		text: 'Processing stopped early. The pattern is under To review; some previews may be missing.'
	}
];

function fakeJob(state: 'running' | 'failed', failure?: UploadFailureCase) {
	return {
		id: FAKE_JOB_ID,
		kind: 'ingest',
		state,
		filename: 'pattern.zip',
		size_bytes: 22,
		pattern_id: failure?.patternId ?? null,
		result: null,
		error: failure ? { code: failure.code, params: failure.params ?? {} } : null,
		steps: [
			{ key: 'uploading', state: 'done', detail: {} },
			{ key: 'unpacking', state: state === 'failed' ? 'failed' : 'active', detail: {} }
		]
	};
}

async function chooseFiles(
	page: Page,
	testInfo: TestInfo,
	files: { name: string; body: string }[]
) {
	const chooser = page.waitForEvent('filechooser');
	if (isPhone(testInfo)) {
		await page.getByRole('button', { name: 'Choose ZIP file' }).click();
	} else {
		await page.getByTestId('top-bar').getByRole('button', { name: 'Upload' }).click();
	}
	await (
		await chooser
	).setFiles(
		files.map(({ name, body }) => ({
			name,
			mimeType: 'application/zip',
			buffer: Buffer.from(body)
		}))
	);
}

/** Only tablet and laptop take files dropped on the window, and with them more than one at once. */
async function dropFiles(page: Page, files: { name: string; body: string }[]) {
	const dataTransfer = await page.evaluateHandle((dropped) => {
		const transfer = new DataTransfer();
		for (const { name, body } of dropped) {
			transfer.items.add(new File([body], name, { type: 'application/zip' }));
		}
		return transfer;
	}, files);
	await page.dispatchEvent('body', 'dragenter', { dataTransfer });
	await expect(page.getByText('Drop to add to your library')).toBeVisible();
	await page.dispatchEvent('body', 'drop', { dataTransfer });
}

async function expectFailure(page: Page, { patternId, text }: UploadFailureCase) {
	const banner = page.getByRole(patternId ? 'status' : 'alert').filter({ hasText: text });
	await expect(banner).toBeVisible();
	await banner.getByRole('button', { name: 'Close' }).click();
	await expect(banner).toBeHidden();
}

async function fulfillUpload(route: Route, status: number, body: unknown) {
	await route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });
}

test('each upload error shows its own text in the panel', async ({ page }, testInfo) => {
	await page.goto(isPhone(testInfo) ? '/upload' : '/');
	await expect(page.getByRole('main')).not.toBeEmpty();
	const zip = [{ name: 'pattern.zip', body: 'PK not really a zip' }];

	if (!isPhone(testInfo)) {
		await test.step('two files at once', async () => {
			await dropFiles(page, [...zip, { name: 'second.zip', body: 'PK' }]);
			await expectFailure(page, { code: 'one_zip_at_a_time', text: 'One ZIP at a time' });
		});
	}

	for (const refused of REFUSED_UPLOADS) {
		await test.step(refused.code, async () => {
			await page.route(UPLOAD_REQUEST, (route) =>
				fulfillUpload(route, refused.status, {
					error: { code: refused.code, params: refused.params ?? {} }
				})
			);
			await chooseFiles(page, testInfo, zip);
			await expectFailure(page, refused);
			await page.unroute(UPLOAD_REQUEST);
		});
	}

	for (const failed of FAILED_JOBS) {
		await test.step(`${failed.code}${failed.patternId ? ' with a pattern' : ''}`, async () => {
			await page.route(UPLOAD_REQUEST, (route) =>
				fulfillUpload(route, 202, { outcome: 'accepted', job: fakeJob('running') })
			);
			await page.route(FAKE_JOB_REQUEST, (route) =>
				fulfillUpload(route, 200, fakeJob('failed', failed))
			);
			await chooseFiles(page, testInfo, zip);
			await expectFailure(page, failed);
			await page.unroute(UPLOAD_REQUEST);
			await page.unroute(FAKE_JOB_REQUEST);
		});
	}
});

function jobAwaitingSuggestions(patternId: number, state: 'running' | 'done') {
	const done = { state: 'done', detail: {} };
	return {
		...fakeJob('running'),
		state,
		pattern_id: patternId,
		result: {
			title: 'Autumn Leaves Set',
			design_count: 6,
			format_count: 4,
			has_duplicate_files: false
		},
		steps: [
			{ key: 'uploading', ...done },
			{ key: 'unpacking', state: 'done', detail: { file_count: 27 } },
			{ key: 'reading_designs', state: 'done', detail: { design_count: 6, format_count: 4 } },
			{ key: 'checking_duplicates', ...done },
			{ key: 'drawing_previews', state: 'done', detail: { done: 6, total: 6 } },
			{ key: 'ai_suggestions', state: state === 'done' ? 'done' : 'active', detail: {} }
		]
	};
}

test('a ready pattern can be reviewed while its AI suggestions are on their way', async ({
	page,
	seedPattern
}, testInfo) => {
	const patternId = await seedPattern('autumn_leaves');
	let state: 'running' | 'done' = 'running';
	await page.route(UPLOAD_REQUEST, (route) =>
		fulfillUpload(route, 202, { outcome: 'accepted', job: fakeJob('running') })
	);
	await page.route(FAKE_JOB_REQUEST, (route) =>
		fulfillUpload(route, 200, jobAwaitingSuggestions(patternId, state))
	);
	await page.goto(isPhone(testInfo) ? '/upload' : '/');
	await chooseFiles(page, testInfo, [{ name: 'pattern.zip', body: 'PK' }]);

	await expect(page.getByText('Ready to review')).toBeVisible();
	await expect(page.getByText('Getting AI suggestions…')).toBeVisible();
	await page.getByRole('button', { name: 'Show steps' }).click();

	const suggestions = page.getByRole('listitem').filter({ hasText: 'Getting AI suggestions' });
	await expect(suggestions).toContainText('In progress');
	const reviewNow = page.getByRole('link', { name: 'Review now' });
	await suggestions.scrollIntoViewIfNeeded();
	await expect(reviewNow).toBeInViewport({ ratio: 1 });
	if (isPhone(testInfo)) {
		await page.evaluate(() => window.scrollTo(0, 0));
		await expect(reviewNow).toBeInViewport({ ratio: 1 });
		const [actions, tabBar] = await Promise.all([
			page.getByText('Keeps it under To review').boundingBox(),
			page.getByTestId('phone-tab-bar').boundingBox()
		]);
		expect(actions!.y + actions!.height).toBeLessThanOrEqual(tabBar!.y);
	}

	state = 'done';
	await expect(page.getByText('Getting AI suggestions')).toHaveCount(0);
	await expect(page.getByText('Ready to review')).toBeVisible();
	await expect(reviewNow).toBeVisible();
});

test('a connection lost during processing keeps the panel and polling resumes', async ({
	page,
	sampleZip
}, testInfo) => {
	const zip = await sampleZip('autumn_leaves');
	await page.goto(isPhone(testInfo) ? '/upload' : '/');
	let connected = false;
	let pollsWhileOffline = 0;
	await page.route(/\/api\/uploads\/[0-9a-f]+$/, async (route) => {
		if (connected) return route.fallback();
		pollsWhileOffline += 1;
		await route.abort('internetdisconnected');
	});

	const chooser = page.waitForEvent('filechooser');
	if (isPhone(testInfo)) {
		await page.getByRole('button', { name: 'Choose ZIP file' }).click();
	} else {
		await page.getByTestId('top-bar').getByRole('button', { name: 'Upload' }).click();
	}
	await (await chooser).setFiles(zip);

	await expect.poll(() => pollsWhileOffline).toBeGreaterThan(2);
	await expect(page.getByText('autumn_leaves.zip')).toBeVisible();
	await expect(page.getByRole('alert')).toHaveCount(0);

	connected = true;
	await expect(page.getByText('Ready to review')).toBeVisible({ timeout: 60_000 });
	const pattern = await page.request.get('/api/patterns/1', { headers: REQUEST_HEADERS });
	expect(pattern.status()).toBe(200);
});
