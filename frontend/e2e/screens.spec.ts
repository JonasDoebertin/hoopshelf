import type { Page, TestInfo } from '@playwright/test';
import { expect, test } from './fixtures';

test.describe.configure({ timeout: 180_000 });

const COLUMNS: Record<string, number> = { phone: 2, tablet: 3, laptop: 4 };
/** The narrowest window of each project's range: a small Android phone and the two breakpoints. */
const NARROWEST_WIDTH: Record<string, number> = { phone: 360, tablet: 640, laptop: 1200 };

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

type Screen = {
	name: string;
	path: string;
	/** Pattern pages trade the phone tab bar for a header with a back link. */
	patternPage?: boolean;
	/** The phone shows only the section; tablet and laptop open the settings around it. */
	settingsSection?: boolean;
	grid?: boolean;
};

/** Ids follow the upload order of `SEEDED_PATTERNS`. */
const SAVED_PATTERN = 1;
const PATTERN_TO_REVIEW = 2;

const SCREENS: Screen[] = [
	{ name: 'library', path: '/', grid: true },
	{ name: 'library as a list', path: '/?view=list' },
	{ name: 'search results', path: '/?q=eiche' },
	{ name: 'to review', path: '/to-review', grid: true },
	{ name: 'pattern', path: `/patterns/${SAVED_PATTERN}`, patternPage: true },
	{ name: 'edit', path: `/patterns/${SAVED_PATTERN}/edit`, patternPage: true },
	{ name: 'review', path: `/patterns/${PATTERN_TO_REVIEW}/review`, patternPage: true },
	{ name: 'upload', path: '/upload' },
	{ name: 'settings', path: '/settings' },
	{ name: 'preferred format', path: '/settings/preferred-format', settingsSection: true },
	{ name: 'categories', path: '/settings/categories', settingsSection: true },
	{ name: 'password', path: '/settings/password', settingsSection: true },
	{ name: 'AI suggestions', path: '/settings/ai', settingsSection: true },
	{ name: 'language', path: '/settings/language', settingsSection: true },
	{ name: 'page not found', path: '/patterns/999' }
];

/** The elements that reach past the right edge of the window, to name the culprit. */
async function overflow(page: Page) {
	return page.evaluate(() => {
		const { scrollWidth, clientWidth } = document.documentElement;
		if (scrollWidth <= clientWidth) return null;
		const describe = (element: Element) => {
			const classes = [...element.classList].filter((name) => !name.startsWith('s-'));
			return [element.tagName.toLowerCase(), ...classes].join('.');
		};
		const culprits = [...document.body.querySelectorAll('*')]
			.filter((element) => element.getBoundingClientRect().right > clientWidth + 0.5)
			.filter(
				(element) =>
					!element.parentElement ||
					element.parentElement.getBoundingClientRect().right <= clientWidth + 0.5
			)
			.map((element) => `${describe(element)} ends at ${element.getBoundingClientRect().right}`);
		return { scrollWidth, clientWidth, culprits };
	});
}

async function expectNoSidewaysScrolling(page: Page, screen: string) {
	expect.soft(await overflow(page), `${screen} scrolls sideways`).toBeNull();
}

/** Checks the screen also at the narrowest width the project's layout has to fit. */
async function expectNoSidewaysScrollingDownToNarrowest(
	page: Page,
	testInfo: TestInfo,
	screen: string
) {
	await expectNoSidewaysScrolling(page, screen);
	const viewport = page.viewportSize();
	if (!viewport) return;
	const width = NARROWEST_WIDTH[testInfo.project.name];
	await page.setViewportSize({ ...viewport, width });
	await expectNoSidewaysScrolling(page, `${screen} at ${width} px`);
	await page.setViewportSize(viewport);
}

async function expectNavigation(page: Page, testInfo: TestInfo, screen: Screen) {
	const topBar = page.getByTestId('top-bar');
	const phoneHeader = page.getByTestId('phone-header');
	const phoneTabBar = page.getByTestId('phone-tab-bar');
	const phonePageHeader = page.getByTestId('phone-page-header');
	if (!isPhone(testInfo)) {
		await expect.soft(topBar, `${screen.name} shows the top bar`).toBeVisible();
		await expect.soft(phoneHeader).toBeHidden();
		await expect.soft(phoneTabBar).toBeHidden();
		await expect.soft(phonePageHeader).toBeHidden();
		return;
	}
	await expect.soft(topBar, `${screen.name} hides the top bar`).toBeHidden();
	if (screen.patternPage) {
		await expect.soft(phonePageHeader, `${screen.name} has a back link`).toBeVisible();
		await expect.soft(phoneTabBar, `${screen.name} has no tab bar`).toBeHidden();
	} else if (screen.settingsSection) {
		await expect.soft(phonePageHeader, `${screen.name} has a back link`).toBeVisible();
		await expect.soft(phoneTabBar, `${screen.name} shows the tab bar`).toBeVisible();
	} else {
		await expect.soft(phoneHeader, `${screen.name} shows the phone header`).toBeVisible();
		await expect.soft(phoneTabBar, `${screen.name} shows the tab bar`).toBeVisible();
	}
}

async function expectColumns(page: Page, testInfo: TestInfo, screen: string) {
	const grid = page.getByTestId('pattern-grid');
	await expect(grid.getByRole('link').first()).toBeVisible();
	const columns = await grid.evaluate(
		(element) => getComputedStyle(element).gridTemplateColumns.split(' ').length
	);
	expect.soft(columns, `${screen} columns`).toBe(COLUMNS[testInfo.project.name]);
}

async function open(page: Page, path: string) {
	await page.goto(path);
	await expect(page.getByRole('main')).not.toBeEmpty();
	await page.waitForLoadState('networkidle');
}

test('the empty library fits the screen', async ({ page }, testInfo) => {
	await open(page, '/');
	await expectNoSidewaysScrollingDownToNarrowest(page, testInfo, 'empty library');
	await expectNavigation(page, testInfo, { name: 'empty library', path: '/' });
});

test('every screen fits the screen size with its navigation', async ({
	page,
	seedLibrary
}, testInfo) => {
	await seedLibrary();

	for (const screen of SCREENS) {
		await test.step(screen.name, async () => {
			await open(page, screen.path);
			await expectNoSidewaysScrollingDownToNarrowest(page, testInfo, screen.name);
			await expectNavigation(page, testInfo, screen);
			if (screen.grid) await expectColumns(page, testInfo, screen.name);
		});
	}
});

test('every section of a pattern fits the phone', async ({ page, seedLibrary }, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone shows the pattern in tabs');
	await seedLibrary();
	await open(page, `/patterns/${SAVED_PATTERN}`);

	const tabs = page.getByRole('tab');
	for (const tab of await tabs.all()) {
		const name = (await tab.textContent())?.trim() ?? '';
		await tab.click();
		await expect(tab).toHaveAttribute('aria-selected', 'true');
		await expectNoSidewaysScrollingDownToNarrowest(page, testInfo, `pattern tab ${name}`);
	}
});
