import type { Locator, Page, TestInfo } from '@playwright/test';
import { startAiService, SUGGESTED_TITLE } from './ai-service';
import { expectNoAxeViolations, smallTargets } from './a11y';
import { expect, REQUEST_HEADERS, test } from './fixtures';

test.describe.configure({ timeout: 240_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';
const isTouch = (testInfo: TestInfo) => testInfo.project.name !== 'laptop';

const MAX_TAB_STOPS = 120;

/** Ids follow the upload order of `SEEDED_PATTERNS`. */
const SAVED_PATTERN = 1;
const PATTERN_TO_REVIEW = 2;

const SCREENS = [
	{ name: 'library', path: '/' },
	{ name: 'library as a list', path: '/?view=list' },
	{ name: 'search results', path: '/?q=eiche' },
	{ name: 'search results with a match in a PDF', path: '/?q=stickvlies' },
	{ name: 'search without results', path: '/?q=nothing-like-this' },
	{ name: 'to review', path: '/to-review' },
	{ name: 'pattern', path: `/patterns/${SAVED_PATTERN}` },
	{ name: 'edit', path: `/patterns/${SAVED_PATTERN}/edit` },
	{ name: 'review', path: `/patterns/${PATTERN_TO_REVIEW}/review` },
	{ name: 'upload', path: '/upload' },
	{ name: 'settings', path: '/settings' },
	{ name: 'preferred format', path: '/settings/preferred-format' },
	{ name: 'categories', path: '/settings/categories' },
	{ name: 'password', path: '/settings/password' },
	{ name: 'AI suggestions', path: '/settings/ai' },
	{ name: 'language', path: '/settings/language' },
	{ name: 'about', path: '/settings/about' },
	{ name: 'page not found', path: '/patterns/999' }
];

async function open(page: Page, path: string) {
	await page.goto(path);
	await expect(page.getByRole('main')).not.toBeEmpty();
	await page.waitForLoadState('networkidle');
}

async function expectTouchTargets(
	page: Page,
	testInfo: TestInfo,
	screen: string,
	overlay?: Locator
) {
	if (!isTouch(testInfo)) return;
	expect
		.soft(await smallTargets(page, overlay), `${screen} has touch targets of 44 px`)
		.toEqual([]);
}

/** Scans the page; with an open overlay only the overlay is measured for touch targets. */
async function checkScreen(page: Page, testInfo: TestInfo, screen: string, overlay?: Locator) {
	await expectNoAxeViolations(page, screen);
	await expectTouchTargets(page, testInfo, screen, overlay);
}

test('every screen meets WCAG AA and has touch-sized targets', async ({
	page,
	seedLibrary
}, testInfo) => {
	await open(page, '/');
	await checkScreen(page, testInfo, 'empty library');

	await seedLibrary();
	for (const screen of SCREENS) {
		await test.step(screen.name, async () => {
			await open(page, screen.path);
			await checkScreen(page, testInfo, screen.name);
			await expect
				.soft(page.getByRole('heading', { level: 1 }), `${screen.name} has one main heading`)
				.toHaveCount(1);
		});
	}
});

test('every section of a pattern on the phone meets WCAG AA', async ({
	page,
	seedLibrary
}, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone shows the pattern in tabs');
	await seedLibrary();
	await open(page, `/patterns/${SAVED_PATTERN}`);

	for (const tab of await page.getByRole('tab').all()) {
		const name = (await tab.textContent())?.trim() ?? '';
		await tab.click();
		await expect(tab).toHaveAttribute('aria-selected', 'true');
		await checkScreen(page, testInfo, `pattern tab ${name}`);
	}
});

test.describe('every overlay meets WCAG AA', () => {
	test.beforeEach(async ({ seedLibrary }) => {
		await seedLibrary();
	});

	test('the delete prompt and the phone action sheet', async ({ page }, testInfo) => {
		await open(page, `/patterns/${SAVED_PATTERN}`);
		if (isPhone(testInfo)) {
			await page.getByRole('button', { name: 'More actions' }).click();
			const sheet = page.getByRole('dialog');
			await expect(sheet).toBeVisible();
			await checkScreen(page, testInfo, 'action sheet');
			await sheet.getByRole('button', { name: 'Delete', exact: true }).click();
		} else {
			await page.getByRole('button', { name: 'Delete', exact: true }).click();
		}
		await expect(page.getByRole('dialog', { name: /^Delete/ })).toBeVisible();
		await checkScreen(page, testInfo, 'delete prompt');
	});

	test('the download menu', async ({ page }, testInfo) => {
		test.skip(isPhone(testInfo), 'The phone offers other formats in the action sheet');
		await open(page, `/patterns/${SAVED_PATTERN}`);
		await page.getByRole('button', { name: 'Other format' }).click();
		const menu = page.getByRole('menu');
		await expect(menu).toBeVisible();
		await checkScreen(page, testInfo, 'download menu', menu);
	});

	test('the filter menu or sheet', async ({ page }, testInfo) => {
		await open(page, '/');
		await page
			.getByRole('group', { name: 'Filters' })
			.getByRole('button', { name: /^Category/ })
			.click();
		const menu = page.getByRole(isPhone(testInfo) ? 'dialog' : 'menu');
		await expect(menu).toBeVisible();
		await checkScreen(page, testInfo, 'filter menu', menu);
	});

	test('the category combobox', async ({ page }, testInfo) => {
		await open(page, `/patterns/${SAVED_PATTERN}/edit`);
		await page.getByRole('combobox', { name: 'Category' }).fill('S');
		const options = page.getByRole('listbox');
		await expect(options).toBeVisible();
		await checkScreen(page, testInfo, 'category combobox', options);
	});

	test('the design picker', async ({ page }, testInfo) => {
		await open(page, `/patterns/${SAVED_PATTERN}/edit`);
		const files = page.getByRole('button', { name: /^Actions for .+\.\w+$/ });
		if (isPhone(testInfo)) {
			await page.getByRole('article').first().getByRole('button', { expanded: false }).click();
			await files.first().click();
			const sheet = page.getByRole('dialog');
			await expect(sheet).toBeVisible();
			await checkScreen(page, testInfo, 'file action sheet');
			await sheet.getByRole('button', { name: 'Move to design…' }).click();
		} else {
			await files.first().click();
			const menu = page.getByRole('menu');
			await expect(menu).toBeVisible();
			await checkScreen(page, testInfo, 'file action menu', menu);
			await menu.getByRole('menuitem', { name: 'Move to design…' }).click();
		}
		await expect(page.getByRole('dialog', { name: /^Move/ })).toBeVisible();
		await checkScreen(page, testInfo, 'design picker');
	});
});

test('the upload states meet WCAG AA', async ({ page, sampleZip }, testInfo) => {
	await open(page, isPhone(testInfo) ? '/upload' : '/');
	const chooser = page.waitForEvent('filechooser');
	await page
		.getByRole('button', { name: isPhone(testInfo) ? 'Choose ZIP file' : 'Upload' })
		.first()
		.click();
	await (await chooser).setFiles(await sampleZip('autumn_leaves'));
	await expect(page.getByText('Ready to review')).toBeVisible({ timeout: 60_000 });
	await checkScreen(page, testInfo, 'upload ready');
});

test('the AI suggestions and their settings meet WCAG AA', async ({
	page,
	request,
	seedPattern
}, testInfo) => {
	const service = await startAiService();
	try {
		const enabled = await request.patch('/api/settings', {
			headers: REQUEST_HEADERS,
			data: { ai: { enabled: true, endpoint_url: service.url } }
		});
		expect(enabled.status(), await enabled.text()).toBe(200);
		await seedPattern('autumn_leaves');

		await open(page, '/patterns/1/review');
		const titleSuggestion = page.getByRole('group', { name: `Suggested ${SUGGESTED_TITLE}` });
		await expect(titleSuggestion).toBeVisible({ timeout: 30_000 });
		await checkScreen(page, testInfo, 'review with AI suggestions');

		await titleSuggestion.getByRole('button', { name: 'Accept' }).click();
		await expect(page.getByRole('button', { name: 'Undo' })).toBeVisible();
		await checkScreen(page, testInfo, 'review with an accepted suggestion');

		await open(page, '/settings/ai');
		await checkScreen(page, testInfo, 'AI settings switched on');
	} finally {
		await service.stop();
	}
});

/** Presses Tab until the target has focus, and fails when it never gets there. */
async function tabTo(page: Page, target: Locator, description: string) {
	await expect(target.first()).toBeVisible();
	for (let stop = 0; stop < MAX_TAB_STOPS; stop += 1) {
		if (
			await target.evaluateAll((all) => all.some((element) => element === document.activeElement))
		)
			return;
		await page.keyboard.press('Tab');
	}
	throw new Error(`Tab never reaches ${description}`);
}

async function pressOn(page: Page, target: Locator, description: string, key = 'Enter') {
	await tabTo(page, target, description);
	await page.keyboard.press(key);
}

async function typeInto(page: Page, target: Locator, description: string, text: string) {
	await tabTo(page, target, description);
	await page.keyboard.press('ControlOrMeta+A');
	await page.keyboard.type(text);
}

test('upload, review, save, search, download and delete work by keyboard alone', async ({
	page,
	sampleZip
}, testInfo) => {
	await open(page, '/');

	await test.step('upload', async () => {
		const chooser = page.waitForEvent('filechooser');
		if (isPhone(testInfo)) {
			await pressOn(page, page.getByRole('link', { name: 'Upload your first pattern' }), 'upload');
			await expect(page).toHaveURL(/\/upload$/);
			await pressOn(page, page.getByRole('button', { name: 'Choose ZIP file' }), 'choose ZIP');
		} else {
			await pressOn(
				page,
				page.getByRole('button', { name: 'Upload your first pattern' }),
				'upload'
			);
		}
		await (await chooser).setFiles(await sampleZip('autumn_leaves'));
		await expect(page.getByText('Ready to review')).toBeVisible({ timeout: 60_000 });
		await pressOn(page, page.getByRole('link', { name: 'Review now' }), 'review now');
		await expect(page.getByRole('heading', { level: 1, name: 'Review new pattern' })).toBeVisible();
	});

	await test.step('review', async () => {
		await typeInto(page, page.getByRole('textbox', { name: 'Title' }), 'title', 'Oak leaves');
		const category = page.getByRole('combobox', { name: 'Category' });
		await typeInto(page, category, 'category', 'Seasons');
		await expect(page.getByRole('option', { name: 'Create category “Seasons”' })).toBeVisible();
		await page.keyboard.press('ArrowDown');
		await page.keyboard.press('Enter');
		await expect(category).toHaveValue('Seasons');
		await typeInto(page, page.getByRole('textbox', { name: 'Tags' }), 'tags', 'gift');
		await page.keyboard.press('Enter');
		await expect(page.getByText('gift', { exact: true })).toBeVisible();
	});

	await test.step('save', async () => {
		const save = page.getByRole('button', {
			name: isPhone(testInfo) ? 'Save' : 'Save to library',
			exact: true
		});
		await pressOn(page, save, 'save');
		await expect(page).toHaveURL(/\/patterns\/1$/);
		await expect(page.getByRole('heading', { level: 1, name: 'Oak leaves' })).toBeVisible();
	});

	await test.step('download', async () => {
		const download = page.waitForEvent('download');
		await pressOn(page, page.getByRole('link', { name: /^Download all as/ }), 'download all');
		expect((await download).suggestedFilename()).toMatch(/^Oak-leaves_.+\.zip$/);
	});

	await test.step('search', async () => {
		const library = isPhone(testInfo)
			? page.getByTestId('phone-page-header').getByRole('link').first()
			: page.getByTestId('top-bar').getByRole('link', { name: 'Library' });
		await pressOn(page, library, 'library');
		await expect(page).toHaveURL(/\/$/);
		await typeInto(page, page.getByRole('searchbox', { name: 'Search' }), 'search', 'eiche');
		await expect(
			page.getByRole('heading', { level: 1, name: 'Results for “eiche”' })
		).toBeVisible();
		await expect(page.getByRole('status').filter({ hasText: /^1 pattern$/ })).toBeAttached();
		await pressOn(
			page,
			page.getByTestId('pattern-list').getByRole('link', { name: /Oak leaves/ }),
			'search result'
		);
		await expect(page).toHaveURL(/\/patterns\/1$/);
	});

	await test.step('delete', async () => {
		if (isPhone(testInfo)) {
			await pressOn(page, page.getByRole('button', { name: 'More actions' }), 'more actions');
			await pressOn(
				page,
				page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }),
				'delete'
			);
		} else {
			await pressOn(page, page.getByRole('button', { name: 'Delete', exact: true }), 'delete');
		}
		const prompt = page.getByRole('dialog', { name: 'Delete “Oak leaves”?' });
		await expect(prompt).toBeVisible();
		await pressOn(
			page,
			prompt.getByRole('button', { name: isPhone(testInfo) ? 'Confirm' : 'Delete pattern' }),
			'confirm delete'
		);
		await expect(page).toHaveURL(/\/\?q=eiche$/);
		await expect(page.getByRole('link', { name: /Oak leaves/ })).toHaveCount(0);
	});
});

interface LibraryImage {
	thumb_url: string;
	full_url?: string;
	design_id?: number | null;
}

interface PatternDetail {
	title: string;
	cover: LibraryImage | null;
	images: LibraryImage[];
	designs: { id: number; name: string; thumb_url: string | null }[];
}

/** The names that may stand for each image in the library: its design's name and its pattern's title. */
async function libraryImageNames(page: Page): Promise<Record<string, string[]>> {
	const names: Record<string, string[]> = {};
	const add = (url: string | null | undefined, ...candidates: string[]) => {
		if (url) names[url] = [...(names[url] ?? []), ...candidates];
	};
	const list = (await (await page.request.get('/api/patterns?limit=100')).json()) as {
		items: { id: number }[];
	};
	for (const { id } of list.items) {
		const pattern = (await (await page.request.get(`/api/patterns/${id}`)).json()) as PatternDetail;
		const designName = (designId: number | null | undefined) =>
			pattern.designs.filter(({ id }) => id === designId).map(({ name }) => name);
		add(pattern.cover?.thumb_url, pattern.title);
		for (const image of pattern.images) {
			const candidates = [pattern.title, ...designName(image.design_id)];
			add(image.thumb_url, ...candidates);
			add(image.full_url, ...candidates);
		}
		for (const design of pattern.designs) add(design.thumb_url, design.name, pattern.title);
	}
	return names;
}

/**
 * Images name the design or pattern they show. An image inside a link or button stays
 * silent only when the control's name already says which design or pattern it shows.
 */
async function unnamedImages(page: Page, names: Record<string, string[]>) {
	return page.locator('body').evaluate((body, names) => {
		const pathOf = (url: string) => {
			const { pathname, search } = new URL(url, location.origin);
			return pathname + search;
		};
		const namesOf = (image: HTMLImageElement) =>
			Object.entries(names).find(([url]) => pathOf(url) === pathOf(image.src))?.[1] ?? [];
		const accessibleName = (control: Element) => {
			const labelledBy = control.getAttribute('aria-labelledby');
			if (labelledBy) {
				return labelledBy
					.split(/\s+/)
					.map((id) => document.getElementById(id)?.textContent ?? '')
					.join(' ');
			}
			return control.getAttribute('aria-label') ?? control.textContent ?? '';
		};
		const says = (text: string, image: HTMLImageElement) => {
			const candidates = namesOf(image);
			return candidates.length > 0
				? candidates.some((name) => text.includes(name))
				: text.trim() !== '';
		};
		const nameOf = (image: HTMLImageElement) => {
			const control = image.closest('a, button');
			return control && !image.alt.trim() ? accessibleName(control) : image.alt;
		};
		return [...body.querySelectorAll('img')]
			.filter((image) => !image.closest('[aria-hidden="true"], [inert]'))
			.filter((image) => !says(nameOf(image), image))
			.map((image) => `${pathOf(image.src)} named “${nameOf(image).trim()}”`);
	}, names);
}

test('images carry the name of the design or pattern they show', async ({
	page,
	seedLibrary
}, testInfo) => {
	await seedLibrary();
	const names = await libraryImageNames(page);
	for (const path of [
		'/',
		`/patterns/${SAVED_PATTERN}`,
		`/patterns/${SAVED_PATTERN}/edit`,
		`/patterns/${PATTERN_TO_REVIEW}/review`
	]) {
		await open(page, path);
		expect.soft(await unnamedImages(page, names), `images on ${path}`).toEqual([]);
	}
	await open(page, `/patterns/${SAVED_PATTERN}`);
	await expect(page.getByRole('img', { name: /HB_eiche_100/ }).first()).toBeAttached();
	if (isPhone(testInfo)) {
		for (const tab of await page.getByRole('tab').all()) {
			await tab.click();
			const name = (await tab.textContent())?.trim() ?? '';
			expect.soft(await unnamedImages(page, names), `images in the ${name} tab`).toEqual([]);
		}
		await page.getByRole('tab', { name: /Designs/ }).click();
		await expect(
			page.getByRole('article', { name: /HB_eiche_100/ }).getByRole('img', { name: /HB_eiche_100/ })
		).toBeVisible();
	}
});

test('the cover of a finished upload carries the name of its pattern', async ({
	page,
	sampleZip
}, testInfo) => {
	await open(page, isPhone(testInfo) ? '/upload' : '/');
	const chooser = page.waitForEvent('filechooser');
	await page
		.getByRole('button', { name: isPhone(testInfo) ? 'Choose ZIP file' : 'Upload' })
		.first()
		.click();
	await (await chooser).setFiles(await sampleZip('autumn_leaves'));
	await expect(page.getByText('Ready to review')).toBeVisible({ timeout: 60_000 });
	await expect(page.getByRole('img', { name: /Autumn Leaves/ }).first()).toBeVisible();
	expect(await unnamedImages(page, await libraryImageNames(page))).toEqual([]);
});
