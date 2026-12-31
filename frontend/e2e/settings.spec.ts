import type { Page, TestInfo } from '@playwright/test';
import { checkScreen } from './a11y';
import { expect, test } from './fixtures';

test.describe.configure({ timeout: 120_000 });

const REQUEST_HEADERS = { 'X-Hoopshelf-Request': '1' };

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

/** Records every page the browser loads as a whole document from now on. */
function trackDocumentRequests(page: Page): string[] {
	const documents: string[] = [];
	page.on('request', (request) => {
		if (request.resourceType() === 'document') documents.push(request.url());
	});
	return documents;
}

/** A new library brings eight default categories. */
const DEFAULT_CATEGORY_COUNT = 8;

const mainNavigation = (page: Page, name = 'Main') => page.getByRole('navigation', { name });

async function openSection(page: Page, testInfo: TestInfo, label: string) {
	await page.goto('/settings');
	if (isPhone(testInfo)) {
		await page.getByRole('link', { name: new RegExp(`^${label}`) }).click();
		await expect(page.getByTestId('phone-page-header')).toContainText(label);
	}
}

async function createCategory(page: Page, name: string): Promise<number> {
	const response = await page.request.post('/api/categories', {
		headers: REQUEST_HEADERS,
		data: { name }
	});
	expect(response.status(), await response.text()).toBe(201);
	return ((await response.json()) as { id: number }).id;
}

test('the chosen format comes first on the patterns in the library', async ({
	page,
	seedPattern,
	setPreferredFormat
}, testInfo) => {
	await setPreferredFormat('EXP');
	await seedPattern('autumn_leaves', { changes: { status: 'saved' } });
	await openSection(page, testInfo, 'Preferred format');
	const documents = trackDocumentRequests(page);

	const pes = page.getByRole('radio', { name: /^PES/ });
	await expect(page.getByRole('radio', { name: /^EXP/ })).toBeChecked();
	await pes.check();
	await expect(pes).toBeChecked();

	await mainNavigation(page).getByRole('link', { name: 'Library' }).click();
	const preferred = page
		.getByTestId('pattern-grid')
		.getByRole('link')
		.locator('.format-pill.preferred');
	await expect(preferred).toHaveText('PES');
	expect(documents).toEqual([]);
});

test('switching the language changes the interface at once and stays after a reload', async ({
	page,
	allowReload
}, testInfo) => {
	await openSection(page, testInfo, 'Language');
	const documents = trackDocumentRequests(page);

	const languageSaved = page.waitForResponse(
		(response) =>
			response.url().endsWith('/api/settings') && response.request().method() === 'PATCH'
	);
	await page.getByRole('radio', { name: 'Deutsch' }).check();
	expect((await languageSaved).ok()).toBe(true);

	await expect(
		mainNavigation(page, 'Hauptmenü').getByRole('link', { name: 'Bibliothek' })
	).toBeVisible();
	expect(documents).toEqual([]);

	allowReload();
	await page.reload();
	await expect(
		mainNavigation(page, 'Hauptmenü').getByRole('link', { name: 'Bibliothek' })
	).toBeVisible();
	await expect(page.getByRole('radio', { name: 'Deutsch' })).toBeChecked();
});

test('default categories follow the language, renamed ones keep their name', async ({
	page,
	seedPattern
}, testInfo) => {
	const response = await page.request.get('/api/categories');
	const { categories } = (await response.json()) as { categories: { id: number; name: string }[] };
	const idOf = (name: string) => categories.find((category) => category.name === name)?.id;
	await seedPattern('fox', { changes: { status: 'saved', category_id: idOf('Appliqué') } });
	await page.request.patch(`/api/categories/${idOf('Fonts')}`, {
		headers: REQUEST_HEADERS,
		data: { name: 'Letters' }
	});
	await openSection(page, testInfo, 'Categories');
	await expect(page.getByText('Filled designs', { exact: true })).toBeVisible();
	const documents = trackDocumentRequests(page);

	if (isPhone(testInfo)) {
		await page.getByTestId('phone-page-header').getByRole('link', { name: 'Back' }).click();
		await page.getByRole('link', { name: /^Language/ }).click();
	}
	await page.getByRole('radio', { name: 'Deutsch' }).check();
	await expect(page.getByRole('heading', { name: 'Sprache' }).first()).toBeAttached();
	if (isPhone(testInfo)) {
		await page.getByTestId('phone-page-header').getByRole('link', { name: 'Zurück' }).click();
		await page.getByRole('link', { name: /^Kategorien/ }).click();
	}

	await expect(page.getByText('Vollstick', { exact: true })).toBeVisible();
	await expect(page.getByText('Letters', { exact: true })).toBeVisible();
	await expect(page.getByText('Filled designs', { exact: true })).toBeHidden();

	await mainNavigation(page, 'Hauptmenü').getByRole('link', { name: 'Bibliothek' }).click();
	await expect(page.getByTestId('pattern-grid').getByRole('link')).toContainText('Applikation');
	expect(documents).toEqual([]);
});

test('deleting a category keeps its patterns in the library without one', async ({
	page,
	seedPattern
}, testInfo) => {
	const christmas = await createCategory(page, 'Christmas');
	await seedPattern('christmas_gnome', {
		changes: { title: 'Winter Gnome', status: 'saved', category_id: christmas }
	});
	await openSection(page, testInfo, 'Categories');
	if (isPhone(testInfo)) {
		await expect(page.getByTestId('phone-page-header')).toContainText(
			`Settings · ${DEFAULT_CATEGORY_COUNT + 1} categories`
		);
	}

	await page.getByRole('button', { name: 'Delete Christmas' }).click();
	const prompt = page.getByRole('dialog', { name: 'Delete category “Christmas”?' });
	await expect(prompt).toContainText(
		'Christmas has 1 pattern. Patterns in a deleted category stay in the library without a category.'
	);
	await prompt.getByRole('button', { name: 'Delete category' }).click();
	await expect(prompt).toBeHidden();
	await expect(page.getByRole('button', { name: 'Delete Christmas' })).toBeHidden();

	await mainNavigation(page).getByRole('link', { name: 'Library' }).click();
	const pattern = page.getByTestId('pattern-grid').getByRole('link');
	await expect(pattern).toContainText('Winter Gnome');
	await expect(pattern).not.toContainText('Christmas');
});

test('deleted default categories come back with one click', async ({ page }, testInfo) => {
	await openSection(page, testInfo, 'Categories');
	await expect(page.getByText('Default categories')).toBeHidden();

	await page.getByRole('button', { name: 'Delete Line art' }).click();
	await page
		.getByRole('dialog', { name: 'Delete category “Line art”?' })
		.getByRole('button', { name: 'Delete category' })
		.click();
	await expect(page.getByText('Not in your library: Line art.')).toBeVisible();

	await page.getByRole('button', { name: 'Add 1 category' }).click();

	await expect(page.getByRole('button', { name: 'Delete Line art' })).toBeVisible();
	await expect(page.getByText('Default categories')).toBeHidden();
	await expect(page.getByText('1 category added')).toBeVisible();
});

test('a category is renamed in place, or through a sheet on the phone', async ({
	page,
	seedPattern,
	allowReload
}, testInfo) => {
	const kids = await createCategory(page, 'Kids');
	await seedPattern('fox', { changes: { status: 'saved', category_id: kids } });
	await openSection(page, testInfo, 'Categories');

	await page.getByRole('button', { name: 'Rename Kids' }).click();
	if (isPhone(testInfo)) {
		const sheet = page.getByRole('dialog', { name: 'Rename “Kids”' });
		await expect(sheet).toContainText('The only pattern in this category moves with it.');
		await sheet.getByRole('textbox', { name: 'Category name' }).fill('Kids & Baby');
		await sheet.getByRole('button', { name: 'Save name' }).click();
		await expect(sheet).toBeHidden();
	} else {
		const field = page.getByRole('textbox', { name: 'Category name' });
		await field.fill('Kids & Baby');
		await field.press('Enter');
		await expect(field).toBeHidden();
	}
	await expect(page.getByText('Kids & Baby', { exact: true })).toBeVisible();

	allowReload();
	await page.reload();
	await expect(page.getByText('Kids & Baby', { exact: true })).toBeVisible();
});

test('coming back to the tab shows what another tab changed and keeps a name being typed', async ({
	page
}, testInfo) => {
	await createCategory(page, 'Kids');
	await openSection(page, testInfo, 'Categories');
	await page.getByRole('button', { name: 'Rename Kids' }).click();
	const field = isPhone(testInfo)
		? page.getByRole('dialog', { name: 'Rename “Kids”' }).getByRole('textbox')
		: page.getByRole('textbox', { name: 'Category name' });
	await field.fill('Kids & Baby');

	await createCategory(page, 'Seasons');
	await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));

	await expect(page.getByText('Seasons', { exact: true })).toBeVisible();
	await expect(field).toHaveValue('Kids & Baby');
});

const TWELVE_TAGS = Array.from({ length: 12 }, (_, index) => `motif ${index + 1}`);

test('two tags become one on every pattern', async ({ page, seedPattern }, testInfo) => {
	await seedPattern('fox', { changes: { title: 'Fox', status: 'saved', tags: ['xmas'] } });
	await seedPattern('christmas_gnome', {
		changes: { title: 'Gnome', status: 'saved', tags: ['xmas', 'christmas'] }
	});
	await openSection(page, testInfo, 'Tags');
	if (isPhone(testInfo)) {
		await expect(page.getByTestId('phone-page-header')).toContainText('Settings · 2 tags');
	}

	await page.getByRole('button', { name: 'Rename tag xmas' }).click();
	const field = page.getByRole('textbox', { name: 'Tag name' });
	await field.fill('Christmas');
	await expect(field).toHaveAccessibleDescription(
		'“christmas” already exists. Its 1 pattern and the 2 of “xmas” will share that tag.'
	);
	await checkScreen(page, testInfo, 'renaming a tag to an existing one');
	await page.getByRole('button', { name: /^Merge/ }).click();

	await expect(page.getByText('“xmas” merged into “christmas”')).toBeVisible();
	const row = page.getByRole('listitem').filter({ hasText: 'christmas' });
	await expect(row).toContainText('2 patterns');
	await expect(page.getByRole('button', { name: 'Rename tag xmas' })).toBeHidden();

	await page.goto('/?tag=christmas');
	await expect(page.getByTestId('pattern-grid').getByRole('link')).toHaveCount(2);
});

test('a tag is found with the filter, renamed and deleted', async ({
	page,
	seedPattern
}, testInfo) => {
	await seedPattern('fox', {
		changes: { title: 'Fox', status: 'saved', tags: [...TWELVE_TAGS, 'Ärmel'] }
	});
	await openSection(page, testInfo, 'Tags');
	const renameButtons = page.getByRole('button', { name: /^Rename tag/ });
	await expect(renameButtons).toHaveCount(isPhone(testInfo) ? 13 : 10);

	const filter = page.getByRole('searchbox', { name: 'Filter tags…' });
	await filter.fill('nothing');
	await expect(page.getByText('No tag matches.')).toBeVisible();
	await checkScreen(page, testInfo, 'no tag matches');
	await filter.fill('arm');
	await expect(renameButtons).toHaveCount(1);

	await renameButtons.click();
	const field = page.getByRole('textbox', { name: 'Tag name' });
	await field.fill('sleeve');
	await field.press('Enter');
	await expect(page.getByRole('button', { name: 'Rename tag sleeve' })).toBeVisible();

	await page.getByRole('button', { name: 'Delete tag sleeve' }).click();
	const prompt = page.getByRole('dialog', { name: 'Delete tag “sleeve”?' });
	await expect(prompt).toContainText('1 pattern has this tag. It stays in the library without it.');
	await prompt.getByRole('button', { name: 'Delete tag' }).click();
	await expect(prompt).toBeHidden();
	await expect(page.getByText('No tag matches.')).toBeVisible();

	await mainNavigation(page).getByRole('link', { name: 'Library' }).click();
	await expect(page.getByTestId('pattern-grid').getByRole('link')).toContainText('Fox');
});

test('the field for a tag name keeps room on a narrow tablet', async ({
	page,
	seedPattern
}, testInfo) => {
	test.skip(testInfo.project.name !== 'tablet', 'Only a tablet has rows this narrow');
	await seedPattern('fox', { changes: { status: 'saved', tags: ['xmas', 'christmas'] } });
	await page.request.patch('/api/settings', {
		headers: REQUEST_HEADERS,
		data: { language: 'de' }
	});
	await page.setViewportSize({ width: 640, height: 900 });
	await page.goto('/settings/tags');

	await page.getByRole('button', { name: 'Tag xmas umbenennen' }).click();
	const field = page.getByRole('textbox', { name: 'Name des Tags' });
	await field.fill('christmas');

	const merge = page.getByRole('button', { name: 'Zusammenlegen' });
	const hint = page.getByText(/^„christmas“ gibt es schon/);
	const [fieldBox, hintBox, mergeBox] = await Promise.all(
		[field, hint, merge].map((part) => part.boundingBox())
	);
	expect(fieldBox!.width).toBeGreaterThan(200);
	expect(hintBox!.y).toBeGreaterThan(fieldBox!.y);
	expect(mergeBox!.y).toBeGreaterThan(hintBox!.y);
	await checkScreen(page, testInfo, 'renaming a tag on a narrow tablet');
});

test('the phone lists the sections in groups and opens one per page', async ({
	page
}, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone shows the settings menu');
	await page.goto('/settings');

	for (const group of ['Downloads', 'Library', 'Security', 'AI suggestions']) {
		await expect(page.getByRole('heading', { name: group, exact: true })).toBeVisible();
	}
	await expect(page.getByRole('link', { name: /^Preferred format/ })).toContainText('PES');
	await expect(page.getByRole('link', { name: /^Categories/ })).toContainText(
		String(DEFAULT_CATEGORY_COUNT)
	);
	await expect(page.getByRole('link', { name: /^Tags/ })).toContainText('0');
	await expect(page.getByRole('link', { name: /^Language/ })).toContainText('English');
	await expect(page.getByRole('link', { name: /^Password/ })).toContainText('Off');
	await expect(page.getByRole('switch', { name: 'Use an AI service' })).not.toBeChecked();

	await page.getByRole('link', { name: /^Language/ }).click();
	await expect(page).toHaveURL(/\/settings\/language$/);
	await expect(page.getByRole('radio', { name: 'English' })).toBeChecked();
	await expect(page.getByRole('radio', { name: /^PES/ })).toBeHidden();

	await page.getByTestId('phone-page-header').getByRole('link', { name: 'Back' }).click();
	await expect(page).toHaveURL(/\/settings$/);
	await expect(page.getByRole('heading', { name: 'Downloads', exact: true })).toBeVisible();
});

test('a section link on the larger screens scrolls to its card', async ({ page }, testInfo) => {
	test.skip(isPhone(testInfo), 'The phone shows one section per page');
	await page.goto('/settings/language');

	await expect(page.getByRole('heading', { name: 'Language', exact: true })).toBeInViewport();
	await expect(
		page.getByRole('navigation', { name: 'Settings sections' }).getByRole('link', {
			name: 'Language'
		})
	).toHaveAttribute('aria-current', 'location');

	const settingsRequests: string[] = [];
	page.on('request', (request) => {
		if (new URL(request.url()).pathname.startsWith('/api/')) settingsRequests.push(request.url());
	});
	await page
		.getByRole('navigation', { name: 'Settings sections' })
		.getByRole('link', { name: 'Preferred format' })
		.click();
	await expect(page).toHaveURL(/\/settings\/preferred-format$/);
	await expect(
		page.getByRole('heading', { name: 'Preferred format', exact: true })
	).toBeInViewport();
	expect(settingsRequests).toEqual([]);
});

test('a section the settings do not have is not found', async ({ page }) => {
	await page.goto('/settings/backup');

	await expect(
		page.getByRole('heading', { level: 1, name: 'We could not find what you were looking for.' })
	).toBeVisible();
	await expect(page.getByRole('link', { name: 'Back to the library' })).toBeVisible();
});

test('switching AI on in the phone menu asks for the endpoint first', async ({
	page
}, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone shows the settings menu');
	await page.goto('/settings');

	await page.getByRole('switch', { name: 'Use an AI service' }).check();

	await expect(page).toHaveURL(/\/settings\/ai$/);
	await expect(page.getByTestId('phone-page-header')).toContainText('AI suggestions');
	await expect(page.getByRole('switch', { name: 'Use an AI service' })).toBeChecked();
	const endpoint = page.getByRole('textbox', { name: 'Endpoint URL' });
	await expect(endpoint).toBeFocused();
	await endpoint.fill('http://127.0.0.1:9/v1/chat/completions');
	await endpoint.blur();
	await expect
		.poll(async () => {
			const settings = (await (await page.request.get('/api/settings')).json()) as {
				ai: { enabled: boolean };
			};
			return settings.ai.enabled;
		})
		.toBe(true);

	await page.getByTestId('phone-page-header').getByRole('link', { name: 'Back' }).click();
	await expect(page.getByRole('link', { name: /^Connection/ })).toContainText('127.0.0.1:9');
	await page.getByRole('switch', { name: 'Use an AI service' }).uncheck();
	await expect(page.getByRole('link', { name: /^Connection/ })).toBeHidden();
	await expect
		.poll(async () => {
			const settings = (await (await page.request.get('/api/settings')).json()) as {
				ai: { enabled: boolean };
			};
			return settings.ai.enabled;
		})
		.toBe(false);
});
