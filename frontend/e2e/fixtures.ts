import { execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { expect, test as base } from '@playwright/test';

const backendDir = fileURLToPath(new URL('../../backend', import.meta.url));
const run = promisify(execFile);

const REQUEST_HEADERS = { 'X-Hoopshelf-Request': '1' };
const RESET_ATTEMPTS = 50;
const RESET_RETRY_MS = 200;

type Fixtures = {
	sampleZip: (name: string) => Promise<string>;
	resetLibrary: () => Promise<void>;
};

export const test = base.extend<Fixtures>({
	// eslint-disable-next-line no-empty-pattern -- Playwright reads the fixtures a fixture needs from this pattern
	sampleZip: async ({}, use, testInfo) => {
		await use(async (name) => {
			const file = testInfo.outputPath(`${name}.zip`);
			await run(
				'uv',
				['run', '--project', backendDir, 'python', '-m', 'tests.builders', name, file],
				{
					cwd: backendDir
				}
			);
			return file;
		});
	},
	resetLibrary: [
		async ({ request }, use) => {
			const reset = async () => {
				for (let attempt = 1; ; attempt += 1) {
					const response = await request.post('/api/testing/reset', { headers: REQUEST_HEADERS });
					if (response.status() !== 409 || attempt === RESET_ATTEMPTS) {
						expect(response.status(), await response.text()).toBe(204);
						return;
					}
					await new Promise((settle) => setTimeout(settle, RESET_RETRY_MS));
				}
			};
			await reset();
			await use(reset);
		},
		{ auto: true }
	]
});

export { expect };
