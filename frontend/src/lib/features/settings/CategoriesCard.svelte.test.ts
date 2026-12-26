import { page, userEvent } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import {
	addMissingDefaultCategories,
	type CategoryOut,
	deleteCategory,
	renameCategory
} from '#lib/api/editing.js';
import { ApiFailure } from '#lib/api/failure.js';
import { refreshLibrary } from '#lib/api/refresh-library.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import CategoriesCard from './CategoriesCard.svelte';

vi.mock('#lib/api/editing.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api/editing.js')>()),
	addMissingDefaultCategories: vi.fn(),
	renameCategory: vi.fn(),
	deleteCategory: vi.fn()
}));
vi.mock('#lib/api/refresh-library.js', () => ({ refreshLibrary: vi.fn(() => Promise.resolve()) }));

function categories(): CategoryOut[] {
	return [
		{ id: 1, name: 'Animals', pattern_count: 5 },
		{ id: 2, name: 'Christmas', pattern_count: 3 },
		{ id: 3, name: 'Kids', pattern_count: 6 }
	];
}

const onchanged = vi.fn();

function props(missingDefaults: string[] = []) {
	return { categories: categories(), missingDefaults, onchanged };
}

const categoryExists = new ApiFailure({ error: { code: 'category_exists', params: {} } }, 409);

describe('CategoriesCard', () => {
	beforeEach(async () => {
		setLocale('en');
		toasts.clear();
		onchanged.mockReset();
		vi.mocked(addMissingDefaultCategories).mockReset();
		vi.mocked(renameCategory).mockReset();
		vi.mocked(deleteCategory).mockReset();
		vi.mocked(refreshLibrary).mockClear();
		await page.viewport(1280, 900);
	});

	it('lists each category with its pattern count', async () => {
		await render(CategoriesCard, props());

		const rows = page.getByRole('listitem');
		expect(rows.elements()).toHaveLength(3);
		await expect.element(rows.first()).toHaveTextContent('Animals 5 patterns');
		await expect
			.element(
				page.getByText('Patterns in a deleted category stay in the library without a category.')
			)
			.toBeVisible();
	});

	it('renames a category in place on Enter', async () => {
		vi.mocked(renameCategory).mockResolvedValue({ id: 1, name: 'Wildlife', pattern_count: 5 });
		await render(CategoriesCard, props());

		await page.getByRole('button', { name: 'Rename Animals' }).click();
		const field = page.getByRole('textbox', { name: 'Category name' });
		await expect.element(field).toHaveValue('Animals');
		await expect.element(field).toHaveFocus();
		await userEvent.fill(field, 'Wildlife');
		await userEvent.keyboard('{Enter}');

		await expect.element(page.getByText('Wildlife')).toBeVisible();
		expect(renameCategory).toHaveBeenCalledWith(1, 'Wildlife');
		await expect.element(field).not.toBeInTheDocument();
		await expect
			.element(page.getByRole('listitem').last())
			.toHaveTextContent('Wildlife 5 patterns');
		expect(refreshLibrary).toHaveBeenCalled();
		expect(onchanged).toHaveBeenCalledOnce();
	});

	it('drops the change on Escape', async () => {
		await render(CategoriesCard, props());

		await page.getByRole('button', { name: 'Rename Kids' }).click();
		await userEvent.fill(page.getByRole('textbox', { name: 'Category name' }), 'Kids & Baby');
		await userEvent.keyboard('{Escape}');

		await expect.element(page.getByRole('textbox')).not.toBeInTheDocument();
		await expect.element(page.getByText('Kids', { exact: true })).toBeVisible();
		expect(renameCategory).not.toHaveBeenCalled();
	});

	it('keeps the row in edit state and shows why when the name is taken', async () => {
		vi.mocked(renameCategory).mockRejectedValue(categoryExists);
		await render(CategoriesCard, props());

		await page.getByRole('button', { name: 'Rename Kids' }).click();
		const field = page.getByRole('textbox', { name: 'Category name' });
		await userEvent.fill(field, 'Animals');
		await page.getByRole('button', { name: 'Save', exact: true }).click();

		await expect.element(page.getByText('This category already exists.')).toBeVisible();
		await expect.element(field).toHaveValue('Animals');
		await expect.element(field).toHaveAttribute('aria-invalid', 'true');
		expect(refreshLibrary).not.toHaveBeenCalled();

		await userEvent.fill(field, 'Animals 2');
		await expect.element(page.getByText('This category already exists.')).not.toBeInTheDocument();
	});

	it('asks before deleting and names the patterns that stay', async () => {
		vi.mocked(deleteCategory).mockResolvedValue();
		await render(CategoriesCard, props());

		await page.getByRole('button', { name: 'Delete Christmas' }).click();

		const dialog = page.getByRole('dialog', { name: 'Delete category “Christmas”?' });
		await expect.element(dialog).toBeVisible();
		await expect
			.element(
				dialog.getByText(
					'Christmas has 3 patterns. Patterns in a deleted category stay in the library without a category.'
				)
			)
			.toBeVisible();
		await dialog.getByRole('button', { name: 'Delete category' }).click();

		await expect.element(dialog).not.toBeInTheDocument();
		expect(deleteCategory).toHaveBeenCalledWith(2);
		expect(page.getByRole('listitem').elements()).toHaveLength(2);
		await expect.element(page.getByText('Christmas')).not.toBeInTheDocument();
		expect(refreshLibrary).toHaveBeenCalled();
		expect(onchanged).toHaveBeenCalledOnce();
	});

	it('drops a category the server no longer knows and says so', async () => {
		vi.mocked(deleteCategory).mockRejectedValue(new ApiFailure(undefined, 404));
		await render(CategoriesCard, props());

		await page.getByRole('button', { name: 'Delete Christmas' }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Delete category' }).click();

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(page.getByRole('listitem').elements()).toHaveLength(2);
		await expect.element(page.getByText('Christmas')).not.toBeInTheDocument();
		expect(toasts.items.at(-1)?.tone).toBe('danger');
	});

	it('keeps the category when the delete fails for another reason', async () => {
		vi.mocked(deleteCategory).mockRejectedValue(new ApiFailure(undefined, 500));
		await render(CategoriesCard, props());

		await page.getByRole('button', { name: 'Delete Christmas' }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Delete category' }).click();

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(page.getByRole('listitem').elements()).toHaveLength(3);
		expect(toasts.items.at(-1)?.tone).toBe('danger');
	});

	it('keeps the category when deleting is cancelled', async () => {
		await render(CategoriesCard, props());

		await page.getByRole('button', { name: 'Delete Christmas' }).click();
		await page.getByRole('button', { name: 'Cancel' }).click();

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(deleteCategory).not.toHaveBeenCalled();
		expect(page.getByRole('listitem').elements()).toHaveLength(3);
	});

	it('renames through a sheet on the phone', async () => {
		await page.viewport(390, 844);
		vi.mocked(renameCategory)
			.mockRejectedValueOnce(categoryExists)
			.mockResolvedValueOnce({ id: 3, name: 'Kids & Baby', pattern_count: 6 });
		await render(CategoriesCard, props());

		await page.getByRole('button', { name: 'Rename Kids' }).click();

		const sheet = page.getByRole('dialog', { name: 'Rename “Kids”' });
		await expect
			.element(sheet.getByText('All 6 patterns in this category move with it.'))
			.toBeVisible();
		const field = sheet.getByRole('textbox', { name: 'Category name' });
		await expect.element(field).toHaveFocus();
		await userEvent.fill(field, 'Animals');
		await sheet.getByRole('button', { name: 'Save name' }).click();
		await expect.element(sheet.getByText('This category already exists.')).toBeVisible();

		await userEvent.fill(field, 'Kids & Baby');
		await userEvent.keyboard('{Enter}');

		await expect.element(sheet).not.toBeInTheDocument();
		await expect.element(page.getByText('Kids & Baby')).toBeVisible();
		expect(renameCategory).toHaveBeenLastCalledWith(3, 'Kids & Baby');
	});

	it('names a single pattern in words in the rename sheet', async () => {
		await page.viewport(390, 844);
		await render(CategoriesCard, {
			...props(),
			categories: [{ id: 4, name: 'Fonts', pattern_count: 1 }]
		});

		await page.getByRole('button', { name: 'Rename Fonts' }).click();
		await expect
			.element(page.getByText('The only pattern in this category moves with it.'))
			.toBeVisible();
		await page.getByRole('button', { name: 'Cancel' }).click();

		setLocale('de');
		await page.getByRole('button', { name: 'Fonts umbenennen' }).click();
		await expect
			.element(page.getByText('Das eine Muster in dieser Kategorie zieht mit um.'))
			.toBeVisible();
	});

	it('offers nothing while every default category is there', async () => {
		await render(CategoriesCard, props());

		await expect.element(page.getByText('Default categories')).not.toBeInTheDocument();
	});

	it('names the missing default categories and adds them', async () => {
		const fonts = { id: 8, name: 'Fonts', pattern_count: 0 };
		const lineArt = { id: 9, name: 'Line art', pattern_count: 0 };
		vi.mocked(addMissingDefaultCategories).mockResolvedValue({
			categories: [...categories(), fonts, lineArt],
			missing_defaults: []
		});
		await render(CategoriesCard, props(['Fonts', 'Line art']));

		await expect.element(page.getByText('Not in your library: Fonts, Line art.')).toBeVisible();
		await page.getByRole('button', { name: 'Add 2 categories' }).click();

		await expect
			.element(page.getByRole('listitem').last())
			.toHaveTextContent('Line art 0 patterns');
		await expect.element(page.getByText('Default categories')).not.toBeInTheDocument();
		expect(toasts.items.at(-1)?.text).toBe('2 categories added');
		expect(refreshLibrary).toHaveBeenCalled();
	});

	it('keeps offering the default categories when adding them fails', async () => {
		vi.mocked(addMissingDefaultCategories).mockRejectedValue(new ApiFailure(undefined, 500));
		await render(CategoriesCard, props(['Fonts']));

		await page.getByRole('button', { name: 'Add 1 category' }).click();

		await expect.element(page.getByRole('button', { name: 'Add 1 category' })).toBeEnabled();
		expect(page.getByRole('listitem').elements()).toHaveLength(3);
		expect(toasts.items.at(-1)?.tone).toBe('danger');
	});
});
