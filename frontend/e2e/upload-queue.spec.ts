import { writeFile } from 'node:fs/promises';
import type { Page, Route, TestInfo } from '@playwright/test';
import { checkScreen } from './a11y';
import { expect, test } from './fixtures';

const UPLOAD_REQUEST = /\/api\/uploads\?filename=/;
const JOB_REQUEST = /\/api\/uploads\/job-\d+$/;

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

type ChosenFiles = string[] | { name: string; mimeType: string; buffer: Buffer }[];

async function openUploads(page: Page, testInfo: TestInfo) {
	await page.goto(isPhone(testInfo) ? '/upload' : '/');
	await expect(page.getByRole('main')).not.toBeEmpty();
}

async function chooseFiles(page: Page, button: string, files: ChosenFiles) {
	const chooser = page.waitForEvent('filechooser');
	await page.getByRole('button', { name: button, exact: true }).first().click();
	await (await chooser).setFiles(files);
}

const pickButton = (testInfo: TestInfo) => (isPhone(testInfo) ? 'Choose ZIP files' : 'Upload');
const addButton = (testInfo: TestInfo) => (isPhone(testInfo) ? 'Add more ZIPs' : 'Upload');

function fakeZips(...names: string[]) {
	return names.map((name) => ({ name, mimeType: 'application/zip', buffer: Buffer.from('PK') }));
}

function row(page: Page, name: string) {
	return page.getByRole('listitem').filter({ hasText: name });
}

/** Whether the browser would ask before it closes the tab. */
async function closingLosesUploads(page: Page) {
	return page.evaluate(() => {
		const closing = new Event('beforeunload', { cancelable: true });
		window.dispatchEvent(closing);
		return closing.defaultPrevented;
	});
}

function fakeJob(id: string, filename: string, done: boolean) {
	return {
		id,
		kind: 'ingest',
		state: done ? 'done' : 'queued',
		filename,
		size_bytes: 2,
		pattern_id: done ? 90 + Number(id.replace('job-', '')) : null,
		result: done
			? {
					title: `Title of ${filename}`,
					design_count: 6,
					format_count: 4,
					has_duplicate_files: false
				}
			: null,
		error: null,
		steps: [{ key: 'uploading', state: 'done', detail: {} }]
	};
}

/** Accepts uploads one by one as the test allows them, and finishes their jobs on request. */
async function fakeServer(page: Page) {
	const names: string[] = [];
	const finished = new Set<string>();
	const held: (() => void)[] = [];
	const answer = (route: Route, status: number, body: unknown) =>
		route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });

	await page.route(UPLOAD_REQUEST, async (route) => {
		const filename = new URL(route.request().url()).searchParams.get('filename')!;
		names.push(filename);
		const id = `job-${names.length}`;
		await new Promise<void>((accept) => held.push(accept));
		await answer(route, 202, { outcome: 'accepted', job: fakeJob(id, filename, false) });
	});
	await page.route(JOB_REQUEST, async (route) => {
		const id = new URL(route.request().url()).pathname.split('/').at(-1)!;
		const filename = names[Number(id.replace('job-', '')) - 1];
		await answer(route, 200, fakeJob(id, filename, finished.has(filename)));
	});

	return {
		names,
		async acceptNext() {
			await expect.poll(() => held.length).toBeGreaterThan(0);
			held.shift()!();
		},
		finish: (...filenames: string[]) => filenames.forEach((name) => finished.add(name))
	};
}

test('several ZIPs are added one after another, whatever happens to one of them', async ({
	page,
	seedPattern,
	sampleZip
}, testInfo) => {
	await seedPattern('autumn_leaves', { changes: { status: 'saved' } });
	const notAZip = testInfo.outputPath('holiday.jpg');
	await writeFile(notAZip, 'photo');
	await openUploads(page, testInfo);

	await chooseFiles(page, pickButton(testInfo), [
		await sampleZip('autumn_leaves'),
		notAZip,
		await sampleZip('fox'),
		await sampleZip('school_alphabet')
	]);

	await expect(page.getByText('2 new patterns')).toBeVisible({ timeout: 60_000 });
	await expect(page.getByText('Ready to review')).toBeVisible();
	await expect(row(page, 'autumn_leaves.zip')).toContainText('Already in your library');
	await expect(row(page, 'holiday.jpg')).toContainText('This file is not a ZIP.');
	await checkScreen(page, testInfo, 'several uploads finished');

	await page.getByRole('link', { name: 'Review now' }).click();
	await expect(page).toHaveURL(/\/to-review$/);
	await expect(page.getByText('2 new patterns')).toBeHidden();
	await expect(page.getByRole('main').getByRole('link', { name: /Fox|Alphabet/i })).toHaveCount(2);
});

test('the queue shows every ZIP and takes more while it runs', async ({ page }, testInfo) => {
	const server = await fakeServer(page);
	await openUploads(page, testInfo);
	await chooseFiles(page, pickButton(testInfo), fakeZips('a.zip', 'b.zip', 'c.zip'));

	await expect(page.getByText('Adding 3 patterns')).toBeVisible();
	await expect(page.getByText('0 of 3 done')).toBeVisible();
	if (!isPhone(testInfo)) {
		await expect(page.getByRole('listitem').filter({ hasText: '.zip' })).toHaveCount(1);
		await page.getByRole('button', { name: 'Show all ZIPs' }).click();
	}
	await expect(row(page, 'a.zip')).toContainText('Uploading');
	await expect(row(page, 'b.zip')).toContainText('Waiting');
	expect(await closingLosesUploads(page)).toBe(true);

	await server.acceptNext();
	await expect(row(page, 'a.zip')).toContainText('Uploaded, waiting');
	await expect(row(page, 'b.zip')).toContainText('Uploading');
	expect(server.names).toEqual(['a.zip', 'b.zip']);

	await chooseFiles(page, addButton(testInfo), fakeZips('d.zip'));
	await expect(page.getByText('Adding 4 patterns')).toBeVisible();
	await expect(row(page, 'd.zip')).toContainText('Waiting');

	server.finish('a.zip');
	await expect(page.getByText('1 of 4 done')).toBeVisible();
	await expect(row(page, 'Title of a.zip')).toContainText('6 designs · 4 formats');
	await expect(row(page, 'Title of a.zip').getByRole('link')).toHaveAttribute(
		'href',
		'/patterns/91/review'
	);
	await checkScreen(page, testInfo, 'several uploads running');

	for (let left = 3; left > 0; left -= 1) await server.acceptNext();
	await expect(row(page, 'd.zip')).toContainText('Uploaded, waiting');
	expect(await closingLosesUploads(page)).toBe(false);
	await expect(page.getByText(/until every ZIP is uploaded/)).toHaveCount(0);

	server.finish('b.zip', 'c.zip', 'd.zip');
	await expect(page.getByText('4 new patterns')).toBeVisible();
	await page.getByRole('button', { name: 'Later' }).click();
	await expect(page.getByText('4 new patterns')).toBeHidden();
	await expect(page).toHaveURL(/\/$/);
});

test('a queue without news only offers to close it', async ({
	page,
	seedPattern,
	sampleZip
}, testInfo) => {
	await seedPattern('autumn_leaves', { changes: { status: 'saved' } });
	await openUploads(page, testInfo);

	await chooseFiles(page, pickButton(testInfo), [
		await sampleZip('autumn_leaves'),
		await sampleZip('autumn_leaves', 'copy.zip')
	]);

	await expect(page.getByText('No new patterns')).toBeVisible();
	await expect(page.getByRole('link', { name: 'Review now' })).toHaveCount(0);
	await checkScreen(page, testInfo, 'several uploads without news');
	await page.getByRole('button', { name: 'Close' }).click();
	await expect(page.getByText('No new patterns')).toBeHidden();
});

test('finished uploads are announced on other phone screens', async ({ page }, testInfo) => {
	test.skip(!isPhone(testInfo), 'Tablet and laptop always show the panel');
	const server = await fakeServer(page);
	await openUploads(page, testInfo);
	await chooseFiles(page, pickButton(testInfo), fakeZips('a.zip', 'b.zip'));
	await page.getByTestId('phone-tab-bar').getByRole('link', { name: 'Library' }).click();
	await expect(page).toHaveURL(/\/$/);

	server.finish('a.zip', 'b.zip');
	await server.acceptNext();
	await server.acceptNext();

	await page.getByRole('button', { name: 'Review now' }).click();
	await expect(page).toHaveURL(/\/to-review$/);
});
