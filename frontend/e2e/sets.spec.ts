import type { APIRequestContext, Page, TestInfo } from '@playwright/test';
import { checkScreen } from './a11y';
import { expect, REQUEST_HEADERS, test } from './fixtures';
import { sidewaysOverflow } from './overflow';

test.describe.configure({ timeout: 120_000 });

const ZIP_NAME = 'Herbstblaetter_2026.zip';
const SET_TITLE = 'Herbstblätter – Autumn Leaves Set';

const isPhone = (testInfo: TestInfo) => testInfo.project.name === 'phone';

const cards = (page: Page) => page.getByTestId('pattern-grid').getByRole('link');

async function checkDialog(page: Page, testInfo: TestInfo, name: string) {
	await checkScreen(page, testInfo, name);
	expect.soft(await sidewaysOverflow(page), `${name} scrolls sideways`).toBeNull();
}

async function openSplitDialog(page: Page, testInfo: TestInfo) {
	if (isPhone(testInfo)) {
		await page.getByRole('button', { name: 'More actions', exact: true }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Split pattern…' }).click();
	} else {
		await page.getByRole('button', { name: 'Split…' }).last().click();
	}
	const dialog = page.getByRole('dialog', { name: /^Split “/ });
	await expect(dialog).toBeVisible();
	return dialog;
}

async function titlesInLibrary(request: APIRequestContext) {
	const { items } = (await (await request.get('/api/patterns?limit=100')).json()) as {
		items: { id: number; title: string; design_count: number }[];
	};
	return items;
}

async function openSelection(page: Page) {
	await page.getByRole('button', { name: 'Select', exact: true }).click();
	const bar = page.getByRole('region', { name: 'Pick the patterns to merge' });
	await expect(bar).toBeVisible();
	return bar;
}

test('a new ZIP with several motifs becomes one pattern per motif', async ({
	page,
	request,
	seedPattern
}, testInfo) => {
	const setId = await seedPattern('autumn_leaves', { fileName: ZIP_NAME });
	await page.goto(`/patterns/${setId}/review`);

	const question = page.getByRole('region', { name: 'This ZIP holds 3 motifs' });
	await expect(question).toBeVisible();
	await checkDialog(page, testInfo, 'split question');
	await question.getByRole('button', { name: 'Split…' }).click();

	const dialog = page.getByRole('dialog', { name: /^Split “/ });
	await expect(dialog.getByRole('radio', { name: /One pattern per motif/ })).toBeChecked();
	await expect(dialog.getByRole('listitem')).toHaveCount(3);
	await checkDialog(page, testInfo, 'split dialog');
	await dialog.getByRole('button', { name: 'Create 3 patterns' }).click();

	await expect(page).toHaveURL(/\/to-review$/);
	await expect(page.getByText('3 patterns created')).toBeVisible();
	await expect(cards(page)).toHaveCount(3);
	const patterns = await titlesInLibrary(request);
	expect(patterns.map(({ design_count }) => design_count)).toEqual([2, 2, 2]);
	expect(patterns.map(({ id }) => id)).not.toContain(setId);
});

test('a set she keeps does not ask again', async ({ page, seedPattern }) => {
	const setId = await seedPattern('autumn_leaves', { fileName: ZIP_NAME });
	await page.goto(`/patterns/${setId}/review`);

	const question = page.getByRole('region', { name: 'This ZIP holds 3 motifs' });
	await question.getByRole('button', { name: 'Keep as one set' }).click();
	await expect(question).toBeHidden();

	await page.goto(`/patterns/${setId}/review`);
	await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
	await expect(page.getByRole('textbox', { name: 'Title' })).toHaveValue(SET_TITLE);
	await expect(question).toBeHidden();
});

test('single designs leave a set and the rest stays', async ({
	page,
	request,
	seedPattern
}, testInfo) => {
	const setId = await seedPattern('autumn_leaves', {
		fileName: ZIP_NAME,
		changes: { status: 'saved' }
	});
	await page.goto(`/patterns/${setId}/edit`);

	const dialog = await openSplitDialog(page, testInfo);
	await dialog.getByText('Take out some designs').click();
	const create = dialog.getByRole('button', { name: 'Create pattern' });
	const hint = dialog.getByRole('status');
	await expect(create).toBeDisabled();
	await expect(hint).toHaveText('Tick at least one design.');
	await checkDialog(page, testInfo, 'take out designs, nothing ticked');
	const boxes = dialog.getByRole('checkbox');
	for (const box of await boxes.all()) await box.check({ force: true });
	await expect(dialog.getByText('· 6 of 6')).toBeVisible();
	await expect(create).toBeDisabled();
	await expect(hint).toHaveText(
		'Leave at least one design in the set, or choose another way to split above.'
	);
	await expect(hint).toBeInViewport({ ratio: 1 });
	await checkDialog(page, testInfo, 'take out designs, everything ticked');
	for (const box of await boxes.all()) await box.uncheck({ force: true });
	await dialog.getByText('HB_ahorn_100').click();
	await expect(dialog.getByText('· 1 of 6')).toBeVisible();
	await expect(hint).toBeEmpty();
	await checkDialog(page, testInfo, 'take out designs');
	await create.click();

	await expect(dialog).toBeHidden();
	await expect(page.getByText('is now its own pattern')).toBeVisible();
	await expect(page).toHaveURL(new RegExp(`/patterns/${setId}/edit$`));
	const patterns = await titlesInLibrary(request);
	expect(patterns.map(({ design_count }) => design_count).sort()).toEqual([1, 5]);

	await page.getByRole('button', { name: 'Open', exact: true }).click();
	await expect(page).toHaveURL(/\/patterns\/\d+\/review$/);
});

test('a refused split says why and keeps the dialog open', async ({
	page,
	seedPattern
}, testInfo) => {
	const setId = await seedPattern('autumn_leaves', { fileName: ZIP_NAME });
	await page.goto(`/patterns/${setId}/edit`);
	await page.route('**/api/patterns/*/split', (route) =>
		route.fulfill({
			status: 409,
			json: { error: { code: 'pattern_busy', params: {} } }
		})
	);

	const dialog = await openSplitDialog(page, testInfo);
	await dialog.getByRole('button', { name: /^Create \d+ patterns$/ }).click();

	await expect(dialog.getByRole('alert')).toBeInViewport({ ratio: 1 });
	await expect(dialog.getByRole('button', { name: /^Create \d+ patterns$/ })).toBeFocused();
	await checkDialog(page, testInfo, 'split dialog with an error');
});

test('the buttons and an error stay in sight in a low window with a long list', async ({
	page,
	seedPattern
}, testInfo) => {
	const setId = await seedPattern('school_alphabet');
	await page.setViewportSize({ width: page.viewportSize()?.width ?? 0, height: 480 });
	await page.goto(`/patterns/${setId}/edit`);
	await page.route('**/api/patterns/*/split', (route) => route.fulfill({ status: 500 }));

	const dialog = await openSplitDialog(page, testInfo);
	const create = dialog.getByRole('button', { name: 'Create 27 patterns' });
	await expect(create).toBeInViewport({ ratio: 1 });
	await create.click();

	await expect(dialog.getByRole('alert')).toBeInViewport({ ratio: 1 });
	await expect(create).toBeInViewport({ ratio: 1 });
	await expect(create).toBeFocused();
});

test('patterns merge into one set that keeps every original ZIP', async ({
	page,
	seedPattern
}, testInfo) => {
	await seedPattern('fox', { changes: { status: 'saved', title: 'Fox' } });
	await seedPattern('christmas_gnome', { changes: { status: 'saved', title: 'Gnome' } });
	await seedPattern('herbst_basics', { changes: { status: 'saved', title: 'Leaves' } });
	await page.goto('/');

	const bar = await openSelection(page);
	const merge = bar.getByRole('button', { name: 'Merge…' });
	const grid = page.getByTestId('pattern-grid');
	await expect(merge).toBeDisabled();
	await grid.getByRole('checkbox', { name: /Fox/ }).click();
	await grid.getByRole('checkbox', { name: /Gnome/ }).click();
	await expect(bar.getByRole('status')).toHaveText('2 selected');
	await checkDialog(page, testInfo, 'selection');
	await merge.click();

	const dialog = page.getByRole('dialog', { name: 'Merge 2 patterns into one set' });
	await expect(dialog.getByRole('textbox', { name: 'Title' })).toHaveValue('Fox');
	await dialog.getByText('Gnome').click();
	await expect(dialog.getByRole('textbox', { name: 'Title' })).toHaveValue('Gnome');
	await checkDialog(page, testInfo, 'merge dialog');
	await dialog.getByRole('button', { name: 'Merge patterns' }).click();

	await expect(page.getByText('2 patterns merged')).toBeVisible();
	await expect(bar).toBeHidden();
	await page.goto('/');
	await expect(cards(page)).toHaveCount(2);
	await cards(page).filter({ hasText: 'Gnome' }).click();
	await expect(page.getByRole('heading', { level: 1, name: 'Gnome' })).toBeVisible();

	await page
		.getByRole('button', { name: isPhone(testInfo) ? 'More actions' : 'Original ZIPs' })
		.click();
	const zips = page.getByRole(isPhone(testInfo) ? 'dialog' : 'menu');
	await expect(zips).toBeVisible();
	await checkScreen(page, testInfo, 'original ZIPs', zips);
	const download = page.waitForEvent('download');
	await zips.getByText('christmas_gnome.zip').click();
	expect((await download).suggestedFilename()).toBe('christmas_gnome.zip');
});

test('a merged set splits back into the patterns of its ZIPs', async ({
	page,
	request,
	seedPattern
}, testInfo) => {
	const ids = [
		await seedPattern('autumn_leaves', { changes: { status: 'saved', title: 'Leaves' } }),
		await seedPattern('fox', { changes: { status: 'saved', title: 'Fox in the Woods' } })
	];
	const merged = await request.post('/api/patterns/merge', {
		headers: REQUEST_HEADERS,
		data: { pattern_ids: ids, main_pattern_id: ids[0], title: 'Forest' }
	});
	expect(merged.ok(), await merged.text()).toBe(true);
	const { id } = (await merged.json()) as { id: number };
	await page.goto(`/patterns/${id}/edit`);

	const dialog = await openSplitDialog(page, testInfo);
	await expect(dialog.getByRole('radio', { name: /One pattern per original ZIP/ })).toBeChecked();
	await expect(dialog.getByRole('listitem')).toHaveCount(2);
	await checkDialog(page, testInfo, 'split by ZIP');
	await dialog.getByRole('button', { name: 'Create 2 patterns' }).click();

	await expect(page.getByText('2 patterns created')).toBeVisible();
	const patterns = await titlesInLibrary(request);
	expect(patterns.map(({ title, design_count }) => [title, design_count])).toEqual([
		['Leaves', 6],
		['Fox in the Woods', 1]
	]);
});

test('picks stay when a search hides them', async ({ page, seedPattern }, testInfo) => {
	await seedPattern('fox', { changes: { status: 'saved', title: 'Fox' } });
	await seedPattern('christmas_gnome', { changes: { status: 'saved', title: 'Gnome' } });
	await page.goto('/');

	const bar = await openSelection(page);
	const grid = page.getByTestId('pattern-grid');
	await grid.getByRole('checkbox', { name: /Fox/ }).click();
	await grid.getByRole('checkbox', { name: /Gnome/ }).click();
	await expect(bar.getByRole('status')).toHaveText('2 selected');
	await page.getByRole('searchbox').filter({ visible: true }).first().fill('Fox');

	await expect(page.getByTestId('pattern-list').getByRole('checkbox')).toHaveCount(1);
	await expect(bar.getByRole('status')).toHaveText('2 selected · 1 not shown');
	await checkDialog(page, testInfo, 'selection with hidden picks');
	await expect(bar.getByRole('button', { name: 'Merge…' })).toBeEnabled();
});

test('Select stays in sight and keeps its width on the phone', async ({
	page,
	seedPattern
}, testInfo) => {
	test.skip(!isPhone(testInfo), 'Only the phone has a scrolling row');
	await seedPattern('fox', { changes: { status: 'saved' } });
	await page.goto('/');

	const select = page.getByRole('button', { name: 'Select', exact: true });
	await expect(select).toBeInViewport({ ratio: 1 });
	const before = await select.boundingBox();
	await select.click();
	await expect(select).toHaveAttribute('aria-pressed', 'true');
	expect(await select.boundingBox()).toEqual(before);

	const sort = page.getByRole('button', { name: 'Sort', exact: true });
	await sort.focus();
	const sortBox = await sort.boundingBox();
	expect(sortBox!.x + sortBox!.width).toBeLessThanOrEqual(before!.x);
});

test('selecting in the list ends with Cancel', async ({ page, seedPattern }, testInfo) => {
	await seedPattern('fox', { changes: { status: 'saved' } });
	await page.goto('/?view=list');

	const bar = await openSelection(page);
	await page.getByTestId('pattern-list').getByRole('checkbox').click();
	await expect(bar.getByRole('status')).toHaveText('1 selected');
	await checkDialog(page, testInfo, 'selection in the list');
	await bar.getByRole('button', { name: 'Cancel' }).click();
	await expect(bar).toBeHidden();
	await expect(page.getByTestId('pattern-list').getByRole('link')).toHaveCount(1);
});

test('a ZIP that was split leads to all of its patterns', async ({
	page,
	request,
	seedPattern,
	sampleZip
}, testInfo) => {
	const setId = await seedPattern('autumn_leaves', { fileName: ZIP_NAME });
	const { motifs } = (await (await request.get(`/api/patterns/${setId}`)).json()) as {
		motifs: { design_ids: number[] }[];
	};
	const split = await request.post(`/api/patterns/${setId}/split`, {
		headers: REQUEST_HEADERS,
		data: { groups: motifs.map(({ design_ids }) => design_ids) }
	});
	expect(split.ok(), await split.text()).toBe(true);

	await page.goto(isPhone(testInfo) ? '/upload' : '/');
	const chooser = page.waitForEvent('filechooser');
	await page
		.getByRole('button', { name: isPhone(testInfo) ? 'Choose ZIP files' : 'Upload' })
		.first()
		.click();
	await (await chooser).setFiles(await sampleZip('autumn_leaves', ZIP_NAME));

	const panel = page.getByRole('status', { name: 'You already have these patterns' });
	await expect(panel).toBeVisible({ timeout: 60_000 });
	await expect(panel.getByRole('link')).toHaveCount(3);
	await checkDialog(page, testInfo, 'split ZIP uploaded again');
	await panel.getByRole('link').first().click();
	await expect(page).toHaveURL(/\/patterns\/\d+\/review$/);
});
