import { expect, expectNothingCaught, test } from './fixtures';

const OTHER_ORIGIN = 'http://other-origin.invalid';

/** Each guard must catch its problem; the test then clears it so the fixture does not fail. */
test.describe('the page guards of the fixtures', () => {
	test('catch a request to another origin', async ({ page, pageGuard }) => {
		await page.route(`${OTHER_ORIGIN}/**`, (route) =>
			route.fulfill({ status: 200, contentType: 'image/png', body: '' })
		);
		await page.goto('/');
		await page.evaluate((url) => {
			new Image().src = url;
		}, `${OTHER_ORIGIN}/pixel.png`);
		await expect
			.poll(() => pageGuard.problems.join('\n'))
			.toContain(`The page sent a request to another origin: ${OTHER_ORIGIN}/pixel.png`);
		pageGuard.problems.length = 0;
	});

	test('catch a WebSocket to another origin', async ({ page, pageGuard }) => {
		// The app's own pages refuse the connection by their Content Security Policy.
		const blank = await page.context().newPage();
		await blank.evaluate((url) => {
			const socket = new WebSocket(url);
			socket.onerror = () => {};
		}, 'ws://other-origin.invalid/socket');
		await expect
			.poll(() => pageGuard.problems.join('\n'))
			.toContain('The page opened a WebSocket to another origin: ws://other-origin.invalid/socket');
		pageGuard.problems.length = 0;
	});

	test('catch an error on a page the test opens', async ({ page, pageGuard }) => {
		await page.goto('/');
		const popup = page.waitForEvent('popup');
		await page.evaluate(() => window.open('/', '_blank'));
		const opened = await popup;
		await opened.waitForLoadState();
		expect(pageGuard.problems, 'the first document of a popup is no reload').toEqual([]);
		await opened.evaluate(() => console.error('popup failure'));
		await expect
			.poll(() => pageGuard.problems.join('\n'))
			.toContain('The console logged an error: popup failure');
		pageGuard.problems.length = 0;
	});

	test('catch a reload on a page the test opens', async ({ page, pageGuard }) => {
		await page.goto('/');
		const popup = page.waitForEvent('popup');
		await page.evaluate(() => window.open('/', '_blank'));
		const opened = await popup;
		await opened.waitForLoadState();
		await opened.evaluate(() => location.reload());
		await expect.poll(() => pageGuard.problems.join('\n')).toContain('loaded another document');
		pageGuard.problems.length = 0;
	});

	test('catch an allowed reload that never happened', async ({ page, allowReload, pageGuard }) => {
		await page.goto('/');
		expectNothingCaught(pageGuard);
		allowReload();
		expect(() => expectNothingCaught(pageGuard)).toThrow(
			'a test that calls allowReload() reloads the page that often'
		);
		pageGuard.allowedReloads = 0;
	});
});
