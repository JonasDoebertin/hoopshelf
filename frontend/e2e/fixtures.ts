import { execFile } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { type APIRequestContext, expect, test as base } from '@playwright/test';

const backendDir = fileURLToPath(new URL('../../backend', import.meta.url));
const run = promisify(execFile);

const REQUEST_HEADERS = { 'X-Hoopshelf-Request': '1' };
const RESET_ATTEMPTS = 50;
const RESET_RETRY_MS = 200;

const UPLOAD_TIMEOUT_MS = 60_000;

/** The library the backend `seeded_library` fixture builds: scenario, category, tags. */
export const SEEDED_PATTERNS = [
	{ scenario: 'autumn_leaves', category: 'Seasons', tags: ['leaf', 'gift'], saved: true },
	{ scenario: 'herbst_basics', category: 'Seasons', tags: ['leaf'], saved: false },
	{ scenario: 'school_alphabet', category: 'Fonts', tags: ['baby'], saved: true },
	{ scenario: 'fox', category: 'Animals', tags: ['baby', 'gift'], saved: true },
	{ scenario: 'christmas_gnome', category: 'Christmas', tags: ['gift'], saved: false }
] as const;

type Fixtures = {
	sampleZip: (name: string) => Promise<string>;
	resetLibrary: () => Promise<void>;
	/** Uploads, categorizes and tags the seeded patterns through the API. */
	seedLibrary: () => Promise<void>;
	/** Adds saved patterns without files, titled `Pattern 001` and up. */
	seedBarePatterns: (count: number) => Promise<void>;
};

type UploadJob = { id: string; state: string; pattern_id: number | null };

async function uploadThroughApi(request: APIRequestContext, zip: string, filename: string) {
	const accepted = await request.post(`/api/uploads?filename=${encodeURIComponent(filename)}`, {
		headers: REQUEST_HEADERS,
		data: await readFile(zip)
	});
	expect(accepted.status(), await accepted.text()).toBe(202);
	const { job } = (await accepted.json()) as { job: UploadJob };
	let finished: UploadJob = job;
	await expect
		.poll(
			async () => {
				finished = (await (await request.get(`/api/uploads/${job.id}`)).json()) as UploadJob;
				return finished.state;
			},
			{ timeout: UPLOAD_TIMEOUT_MS }
		)
		.toBe('done');
	if (finished.pattern_id === null) throw new Error(`Upload ${filename} created no pattern`);
	return finished.pattern_id;
}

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
	],
	seedBarePatterns: async ({ request }, use) => {
		await use(async (count) => {
			const response = await request.post('/api/testing/bare-patterns', {
				headers: REQUEST_HEADERS,
				data: { count }
			});
			expect(response.status(), await response.text()).toBe(204);
		});
	},
	seedLibrary: async ({ request, sampleZip }, use) => {
		await use(async () => {
			const categoryIds = new Map<string, number>();
			for (const { category } of SEEDED_PATTERNS) {
				if (categoryIds.has(category)) continue;
				const created = await request.post('/api/categories', {
					headers: REQUEST_HEADERS,
					data: { name: category }
				});
				expect(created.status(), await created.text()).toBe(201);
				categoryIds.set(category, ((await created.json()) as { id: number }).id);
			}
			for (const { scenario, category, tags, saved } of SEEDED_PATTERNS) {
				const patternId = await uploadThroughApi(
					request,
					await sampleZip(scenario),
					`${scenario}.zip`
				);
				const changed = await request.patch(`/api/patterns/${patternId}`, {
					headers: REQUEST_HEADERS,
					data: {
						category_id: categoryIds.get(category),
						tags,
						...(saved ? { status: 'saved' } : {})
					}
				});
				expect(changed.status(), await changed.text()).toBe(200);
			}
		});
	}
});

export { expect };
