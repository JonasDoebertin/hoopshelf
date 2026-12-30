import { execFile } from 'node:child_process';
import { mkdir, readFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import {
	type APIRequestContext,
	type BrowserContext,
	type ConsoleMessage,
	expect,
	type Page,
	type Request,
	test as base
} from '@playwright/test';

const backendDir = fileURLToPath(new URL('../../backend', import.meta.url));
const run = promisify(execFile);

export const REQUEST_HEADERS = { 'X-Hoopshelf-Request': '1' };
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

type PatternChanges = Record<string, unknown>;

export type TestOptions = {
	/** The password the e2e server of the project runs with, empty when it runs without one. */
	password: string;
};

type PageGuard = {
	problems: string[];
	loadingByTest: boolean;
	allowedReloads: number;
};

type Fixtures = {
	/** Lets the page load one more document, for a test that reloads or redirects on purpose. */
	allowReload: () => void;
	pageGuard: PageGuard;
	/** Builds a sample ZIP; `fileName` is the name the browser sees, `<name>.zip` by default. */
	sampleZip: (name: string, fileName?: string) => Promise<string>;
	resetLibrary: () => Promise<void>;
	/** Uploads, categorizes and tags the seeded patterns through the API. */
	seedLibrary: () => Promise<void>;
	/** Adds saved patterns without files, titled `Pattern 001` and up. */
	seedBarePatterns: (count: number) => Promise<void>;
	/** Uploads a sample through the API, applies the changes and answers the pattern id. */
	seedPattern: (
		scenario: string,
		options?: { fileName?: string; changes?: PatternChanges }
	) => Promise<number>;
	/** Picks the machine format, as the settings page will. */
	setPreferredFormat: (format: string) => Promise<void>;
};

type UploadJob = { id: string; state: string; pattern_id: number | null };

/** Builds the sample ZIP of a backend scenario at the given path. */
export async function buildSampleZip(name: string, file: string): Promise<void> {
	await mkdir(dirname(file), { recursive: true });
	await run('uv', ['run', '--project', backendDir, 'python', '-m', 'tests.builders', name, file], {
		cwd: backendDir
	});
}

/** Uploads a ZIP through the API, waits until it is a pattern and answers its id. */
export async function uploadThroughApi(request: APIRequestContext, zip: string, filename: string) {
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

const FAILED_RESOURCE =
	/^Failed to load resource: (the server responded with a status of |net::ERR_)/;

function isNewDocument(page: Page, request: Request) {
	return (
		request.isNavigationRequest() &&
		request.frame() === page.mainFrame() &&
		request.redirectedFrom() === null
	);
}

/**
 * Every document after the first one is a full page load, unless the test itself asked for it.
 * A page the context opens later starts with its own first document.
 */
function guardDocuments(page: Page, guard: PageGuard, opened: boolean) {
	let awaitingFirstDocument = opened;
	if (opened) page.once('domcontentloaded', () => (awaitingFirstDocument = false));
	const goto = page.goto.bind(page);
	page.goto = async (url, options) => {
		guard.loadingByTest = true;
		try {
			return await goto(url, options);
		} finally {
			guard.loadingByTest = false;
		}
	};
	page.on('request', (request) => {
		if (!isNewDocument(page, request) || guard.loadingByTest) return;
		if (awaitingFirstDocument) {
			awaitingFirstDocument = false;
			return;
		}
		if (guard.allowedReloads > 0) guard.allowedReloads -= 1;
		else guard.problems.push(`The page loaded another document: ${request.url()}`);
	});
}

function guardOrigin(context: BrowserContext, origin: string, guard: PageGuard) {
	context.on('request', (request) => {
		const { protocol, origin: requestOrigin } = new URL(request.url());
		if (protocol === 'data:' || protocol === 'blob:' || requestOrigin === origin) return;
		guard.problems.push(`The page sent a request to another origin: ${request.url()}`);
	});
}

/** The request event of the context sees HTTP only, so a WebSocket needs its own check. */
function guardWebSockets(page: Page, origin: string, guard: PageGuard) {
	page.on('websocket', (socket) => {
		if (new URL(socket.url()).host === new URL(origin).host) return;
		guard.problems.push(`The page opened a WebSocket to another origin: ${socket.url()}`);
	});
}

/**
 * The app answers a failed API call, or one that never reached the server, with a message of its
 * own; the browser still logs it.
 */
function isFailedApiCall(message: ConsoleMessage, origin: string) {
	return (
		FAILED_RESOURCE.test(message.text()) && message.location().url.startsWith(`${origin}/api/`)
	);
}

function guardConsole(page: Page, origin: string, guard: PageGuard) {
	page.on('console', (message) => {
		if (message.type() !== 'error' || isFailedApiCall(message, origin)) return;
		guard.problems.push(`The console logged an error: ${message.text()}`);
	});
	page.on('pageerror', (error) => {
		guard.problems.push(`The page threw: ${error.message}`);
	});
}

export async function signInThroughApi(request: APIRequestContext, password: string) {
	const response = await request.post('/api/session', {
		headers: REQUEST_HEADERS,
		data: { password }
	});
	expect(response.status(), await response.text()).toBe(204);
}

/** What the page guards check once a test is over; the guards' own test calls it too. */
export function expectNothingCaught(guard: PageGuard): void {
	expect(guard.problems, 'every page stays one document on its own origin without errors').toEqual(
		[]
	);
	expect(guard.allowedReloads, 'a test that calls allowReload() reloads the page that often').toBe(
		0
	);
}

export const test = base.extend<TestOptions & Fixtures>({
	password: ['', { option: true }],
	// eslint-disable-next-line no-empty-pattern -- Playwright reads the fixtures a fixture needs from this pattern
	pageGuard: async ({}, use) => {
		await use({ problems: [], loadingByTest: false, allowedReloads: 0 });
	},
	allowReload: async ({ pageGuard }, use) => {
		await use(() => {
			pageGuard.allowedReloads += 1;
		});
	},
	page: async ({ page, baseURL, pageGuard }, use) => {
		const origin = new URL(baseURL ?? '').origin;
		const guardPage = (guarded: Page, opened: boolean) => {
			guardDocuments(guarded, pageGuard, opened);
			guardWebSockets(guarded, origin, pageGuard);
			guardConsole(guarded, origin, pageGuard);
		};
		guardPage(page, false);
		guardOrigin(page.context(), origin, pageGuard);
		page.context().on('page', (opened) => guardPage(opened, true));
		await use(page);
		expectNothingCaught(pageGuard);
	},
	// eslint-disable-next-line no-empty-pattern -- Playwright reads the fixtures a fixture needs from this pattern
	sampleZip: async ({}, use, testInfo) => {
		await use(async (name, fileName = `${name}.zip`) => {
			const file = testInfo.outputPath(name, fileName);
			await buildSampleZip(name, file);
			return file;
		});
	},
	resetLibrary: [
		async ({ request, password }, use) => {
			const reset = async () => {
				if (password) await signInThroughApi(request, password);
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
	seedPattern: async ({ request, sampleZip }, use) => {
		await use(async (scenario, { fileName = `${scenario}.zip`, changes } = {}) => {
			const patternId = await uploadThroughApi(
				request,
				await sampleZip(scenario, fileName),
				fileName
			);
			if (changes) {
				const changed = await request.patch(`/api/patterns/${patternId}`, {
					headers: REQUEST_HEADERS,
					data: changes
				});
				expect(changed.status(), await changed.text()).toBe(200);
			}
			return patternId;
		});
	},
	setPreferredFormat: async ({ request }, use) => {
		await use(async (format) => {
			const response = await request.patch('/api/settings', {
				headers: REQUEST_HEADERS,
				data: { preferred_format: format }
			});
			expect(response.status(), await response.text()).toBe(200);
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
				expect(created.ok(), await created.text()).toBe(true);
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

/** Opens the review of the pattern just uploaded; the empty library has a link of the same name to the whole list. */
export function reviewNowLink(page: Page, name = 'Review now') {
	return page.getByRole('link', { name }).and(page.locator('[href$="/review"]'));
}

export { expect };
