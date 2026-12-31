import type { Page, TestInfo } from '@playwright/test';
import { expect, test } from './fixtures';

test.describe.configure({ timeout: 240_000 });

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';
const SKELETON_HOLD_MS = 1500;

/** Everything on the page that runs or is set up to run an animation or a transition. */
async function motion(page: Page) {
	return page.evaluate(() => {
		const findings: string[] = [];
		const positive = (durations: string) =>
			durations.split(',').some((duration) => Number.parseFloat(duration) > 0);
		for (const element of document.querySelectorAll('*')) {
			const style = getComputedStyle(element);
			const label = `${element.tagName.toLowerCase()}.${element.getAttribute('class') ?? ''}`;
			if (positive(style.transitionDuration)) findings.push(`${label} has a transition`);
			if (style.animationName !== 'none' && positive(style.animationDuration)) {
				findings.push(`${label} runs ${style.animationName}`);
			}
		}
		for (const animation of document.getAnimations()) {
			findings.push(`${animation.constructor.name} is running`);
		}
		return [...new Set(findings)];
	});
}

async function open(page: Page, path: string) {
	await page.goto(path);
	await expect(page.getByRole('main')).not.toBeEmpty();
	await page.waitForLoadState('networkidle');
}

async function holdApi(page: Page, pattern: string) {
	await page.route(pattern, async (route) => {
		await new Promise((settle) => setTimeout(settle, SKELETON_HOLD_MS));
		await route.continue().catch(() => {});
	});
}

test.describe('with a preference for reduced motion', () => {
	test.use({ reducedMotion: 'reduce' });

	test.beforeEach(async ({ seedLibrary }) => {
		await seedLibrary();
	});

	test('the library skeleton stands still', async ({ page }) => {
		await holdApi(page, '**/api/patterns?*');
		await page.goto('/', { waitUntil: 'commit' });
		await expect(page.locator('.skeleton-card').first()).toBeVisible();
		expect(await motion(page)).toEqual([]);
	});

	test('the detail page skeleton stands still', async ({ page }) => {
		await open(page, '/');
		await holdApi(page, '**/api/patterns/*');
		await page
			.getByRole('link', { name: /Autumn Leaves/i })
			.first()
			.click();
		await expect(page.locator('.pattern-page-skeleton')).toBeVisible();
		expect(await motion(page)).toEqual([]);
	});

	test('the library, the pattern and the settings stand still', async ({ page }) => {
		for (const path of ['/', '/?view=list', '/patterns/1', '/upload', '/settings/about']) {
			await open(page, path);
			expect(await motion(page), `${path} has no motion`).toEqual([]);
		}
	});

	test('the sheets, menus and dialogs stand still', async ({ page }, testInfo) => {
		await open(page, '/patterns/1');
		if (isPhone(testInfo)) {
			await page.getByRole('button', { name: 'More actions', exact: true }).click();
			await expect(page.getByRole('dialog')).toBeVisible();
			expect(await motion(page), 'the action sheet has no motion').toEqual([]);
			await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
		} else {
			await page.getByRole('button', { name: 'Delete', exact: true }).click();
		}
		await expect(page.getByRole('dialog', { name: /^Delete/ })).toBeVisible();
		expect(await motion(page), 'the delete prompt has no motion').toEqual([]);
	});
});

test('the scan finds the motion of a skeleton without the preference', async ({
	page,
	seedLibrary
}) => {
	await seedLibrary();
	await holdApi(page, '**/api/patterns?*');
	await page.goto('/', { waitUntil: 'commit' });
	await expect(page.locator('.skeleton-card').first()).toBeVisible();
	expect(await motion(page)).not.toEqual([]);
});

test.describe('with a preference for reduced motion and an empty library', () => {
	test.use({ reducedMotion: 'reduce' });

	test('the upload and the switches stand still', async ({ page, sampleZip }, testInfo) => {
		await open(page, isPhone(testInfo) ? '/upload' : '/');
		const chooser = page.waitForEvent('filechooser');
		await page
			.getByRole('button', { name: isPhone(testInfo) ? 'Choose ZIP files' : 'Upload' })
			.first()
			.click();
		await (await chooser).setFiles(await sampleZip('autumn_leaves'));
		await expect(page.getByText('Ready to review')).toBeVisible({ timeout: 60_000 });
		expect(await motion(page), 'the finished upload has no motion').toEqual([]);

		await open(page, '/settings/ai');
		expect(await motion(page), 'the switches have no motion').toEqual([]);
	});
});
