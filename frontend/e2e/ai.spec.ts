import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import type { Page, TestInfo } from '@playwright/test';
import { expect, test } from './fixtures';

test.describe.configure({ mode: 'serial', timeout: 120_000 });

const REQUEST_HEADERS = { 'X-Hoopshelf-Request': '1' };
const ORIGINAL_TITLE = 'Herbstblätter – Autumn Leaves Set';
const SUGGESTED_TITLE = 'Autumn Leaves Set';
const SUGGESTION_BANNER =
	'Your AI service suggested a title, a category and tags. Accept the ones you want.';

const chatCompletion = {
	id: 'chatcmpl-e2e',
	object: 'chat.completion',
	choices: [
		{
			index: 0,
			finish_reason: 'stop',
			message: {
				role: 'assistant',
				content: JSON.stringify({
					title: SUGGESTED_TITLE,
					category: 'Seasons',
					tags: ['leaf', 'autumn']
				})
			}
		}
	]
};

/** An OpenAI-compatible service on this machine that answers every request with the same suggestion. */
async function startAiService() {
	let held: (() => void)[] | null = null;
	let requestCount = 0;
	const server = createServer((request, response) => {
		request.resume();
		request.on('end', () => {
			requestCount += 1;
			const answer = () => {
				response.writeHead(200, { 'Content-Type': 'application/json' });
				response.end(JSON.stringify(chatCompletion));
			};
			if (held) held.push(answer);
			else answer();
		});
	});
	await new Promise<void>((listening) => server.listen(0, '127.0.0.1', listening));
	const { port } = server.address() as AddressInfo;
	const release = () => {
		const answers = held ?? [];
		held = null;
		for (const answer of answers) answer();
	};
	return {
		url: `http://127.0.0.1:${port}/v1/chat/completions`,
		requestCount: () => requestCount,
		/** Keeps every answer back until `release`. */
		hold: () => {
			held ??= [];
		},
		release,
		stop: () =>
			new Promise<void>((stopped) => {
				release();
				server.closeAllConnections();
				server.close(() => stopped());
			})
	};
}

/** One screen size is enough: the review and settings layouts have their own specs. */
function onlyOnTheLaptop(testInfo: TestInfo) {
	test.skip(testInfo.project.name !== 'laptop', 'Runs on the laptop only');
}

async function uploadAndReview(page: Page, zip: string) {
	await page.goto('/');
	const chooser = page.waitForEvent('filechooser');
	await page.getByTestId('top-bar').getByRole('button', { name: 'Upload' }).click();
	await (await chooser).setFiles(zip);
	await expect(page.getByText('Getting AI suggestions')).toBeVisible();
	await expect(page.getByText('Ready to review')).toBeVisible({ timeout: 60_000 });
	await page.getByRole('link', { name: 'Review now' }).click();
	await expect(page.getByRole('heading', { level: 1, name: 'Review new pattern' })).toBeVisible();
}

test('she sets up an AI service and decides about its suggestions in the review', async ({
	page,
	sampleZip,
	allowReload
}, testInfo) => {
	onlyOnTheLaptop(testInfo);
	const service = await startAiService();
	try {
		await page.goto('/settings/ai');
		await page.getByRole('switch', { name: 'Use an AI service for suggestions' }).check();
		await page.getByRole('textbox', { name: 'Endpoint URL' }).fill(service.url);
		await page.getByRole('button', { name: 'Test connection' }).click();
		await expect(page.getByText(/Connected · answered in \d+\.\d s/)).toBeVisible();
		await expect
			.poll(async () => {
				const settings = (await (await page.request.get('/api/settings')).json()) as {
					ai: unknown;
				};
				return settings.ai;
			})
			.toMatchObject({ enabled: true, endpoint_url: service.url });

		service.hold();
		await uploadAndReview(page, await sampleZip('autumn_leaves'));
		const title = page.getByRole('textbox', { name: 'Title' });
		await expect(title).toHaveValue(ORIGINAL_TITLE);
		const stillWorking = page.getByText(
			'Your AI service is still working on suggestions. You can keep editing meanwhile.'
		);
		await expect(stillWorking).toBeVisible();
		allowReload();
		await page.reload();
		await expect(stillWorking).toBeVisible();
		await expect(page.getByTestId('upload-corner')).toBeEmpty();
		service.release();

		await expect(page.getByText(SUGGESTION_BANNER)).toBeVisible({ timeout: 30_000 });
		const titleSuggestion = page.getByRole('group', { name: `Suggested ${SUGGESTED_TITLE}` });
		await titleSuggestion.getByRole('button', { name: 'Accept' }).click();
		await expect(title).toHaveValue(SUGGESTED_TITLE);
		await expect(page.getByRole('button', { name: 'Undo' })).toBeFocused();

		await page.keyboard.press('Enter');
		await expect(title).toHaveValue(ORIGINAL_TITLE);
		await expect(titleSuggestion.getByRole('button', { name: 'Accept' })).toBeFocused();

		const suggestedTags = page.getByRole('group', { name: 'Suggested tags' });
		await suggestedTags.getByRole('button', { name: 'Add the suggested tag leaf' }).click();
		await expect(page.getByRole('button', { name: 'Remove leaf' })).toBeVisible();
		await suggestedTags.getByRole('button', { name: 'Dismiss all' }).click();
		await expect(suggestedTags).toBeHidden();
		await expect(page.getByRole('button', { name: 'Remove autumn' })).toBeHidden();

		allowReload();
		await page.reload();
		await expect(page.getByRole('textbox', { name: 'Title' })).toHaveValue(ORIGINAL_TITLE);
		await expect(page.getByRole('button', { name: 'Remove leaf' })).toBeVisible();
		await expect(page.getByRole('group', { name: 'Suggested tags' })).toBeHidden();
		expect(service.requestCount()).toBe(2);
	} finally {
		await service.stop();
	}
});

test('an upload finishes and opens its review when the AI service is gone', async ({
	page,
	sampleZip
}, testInfo) => {
	onlyOnTheLaptop(testInfo);
	const service = await startAiService();
	await service.stop();
	const enabled = await page.request.patch('/api/settings', {
		headers: REQUEST_HEADERS,
		data: { ai: { enabled: true, endpoint_url: service.url } }
	});
	expect(enabled.status(), await enabled.text()).toBe(200);

	await uploadAndReview(page, await sampleZip('fox'));

	await expect(
		page.getByText(
			'Your AI service could not make suggestions this time. Everything else works as usual.'
		)
	).toBeVisible({ timeout: 30_000 });
	await expect(page.getByText(SUGGESTION_BANNER)).toBeHidden();
	await expect(page.getByText('Suggested', { exact: true })).toBeHidden();
	await expect(page.getByRole('button', { name: 'Ask AI again' })).toBeVisible();
});
