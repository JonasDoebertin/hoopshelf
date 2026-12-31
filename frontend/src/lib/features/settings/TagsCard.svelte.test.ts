import { page, userEvent } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { deleteTag, mergeTag, renameTag, type TagOut } from '#lib/api/editing.js';
import { ApiFailure } from '#lib/api/failure.js';
import { refreshLibrary } from '#lib/api/refresh-library.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import TagsCard from './TagsCard.svelte';

vi.mock('#lib/api/editing.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api/editing.js')>()),
	renameTag: vi.fn(),
	mergeTag: vi.fn(),
	deleteTag: vi.fn()
}));
vi.mock('#lib/api/refresh-library.js', () => ({ refreshLibrary: vi.fn(() => Promise.resolve()) }));

const onchanged = vi.fn();

function fewTags(): TagOut[] {
	return [
		{ id: 1, name: 'baby', pattern_count: 1 },
		{ id: 2, name: 'christmas', pattern_count: 3 },
		{ id: 3, name: 'xmas', pattern_count: 5 }
	];
}

/** Twelve more tags, "tag01" and up, between "christmas" and "xmas". */
function manyTags(): TagOut[] {
	const [baby, christmas, xmas] = fewTags();
	const others = Array.from({ length: 12 }, (_, index) => ({
		id: 100 + index,
		name: `tag${String(index + 1).padStart(2, '0')}`,
		pattern_count: 2
	}));
	return [baby, christmas, ...others, xmas];
}

const rows = () => page.getByRole('listitem');
const filterField = () => page.getByRole('searchbox', { name: 'Filter tags…' });
const nameField = () => page.getByRole('textbox', { name: 'Tag name' });

describe('TagsCard', () => {
	beforeEach(async () => {
		setLocale('en');
		toasts.clear();
		onchanged.mockReset();
		vi.mocked(renameTag).mockReset();
		vi.mocked(mergeTag).mockReset();
		vi.mocked(deleteTag).mockReset();
		vi.mocked(refreshLibrary).mockClear();
		await page.viewport(1280, 900);
	});

	it('lists a few tags with their pattern counts and without a filter', async () => {
		await render(TagsCard, { tags: fewTags(), onchanged });

		expect(rows().elements()).toHaveLength(3);
		await expect.element(rows().first()).toHaveTextContent('baby 1 pattern');
		await expect.element(rows().last()).toHaveTextContent('xmas 5 patterns');
		await expect.element(filterField()).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: /^Show all/ })).not.toBeInTheDocument();
	});

	it('says where tags come from while there are none', async () => {
		await render(TagsCard, { tags: [], onchanged });

		await expect
			.element(page.getByText('No tags yet. Add them while reviewing a pattern.'))
			.toBeVisible();
		await expect.element(page.getByText(/^Each pattern can have several/)).not.toBeInTheDocument();
	});

	it('starts with ten of many tags and opens the rest', async () => {
		await render(TagsCard, { tags: manyTags(), onchanged });

		expect(rows().elements()).toHaveLength(10);
		const showAll = page.getByRole('button', { name: 'Show all 15 tags' });
		await showAll.click();

		expect(rows().elements()).toHaveLength(15);
		await expect.element(showAll).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: 'Rename tag tag09' })).toHaveFocus();
	});

	it('filters all tags inside words and says when none matches', async () => {
		await render(TagsCard, { tags: manyTags(), onchanged });

		await userEvent.fill(filterField(), 'MAS');
		expect(rows().elements()).toHaveLength(2);
		await expect.element(rows().last()).toHaveTextContent('xmas 5 patterns');
		await expect.element(page.getByRole('button', { name: /^Show all/ })).not.toBeInTheDocument();

		await userEvent.fill(filterField(), 'zebra');
		await expect.element(page.getByText('No tag matches.')).toBeVisible();
		await expect.element(page.getByText(/^Deleting a tag/)).not.toBeInTheDocument();

		await page.getByRole('button', { name: 'Clear search' }).click();
		expect(rows().elements()).toHaveLength(10);
	});

	it('renames a tag in place and keeps it in view under the filter', async () => {
		vi.mocked(renameTag).mockResolvedValue({ id: 3, name: 'holidays', pattern_count: 5 });
		await render(TagsCard, { tags: manyTags(), onchanged });
		await userEvent.fill(filterField(), 'xmas');

		await page.getByRole('button', { name: 'Rename tag xmas' }).click();
		await expect.element(nameField()).toHaveValue('xmas');
		await expect.element(nameField()).toHaveFocus();
		await userEvent.fill(nameField(), ' holidays ');
		await userEvent.keyboard('{Enter}');

		await expect.element(rows()).toHaveTextContent('holidays 5 patterns');
		expect(renameTag).toHaveBeenCalledWith(3, 'holidays');
		await expect.element(page.getByRole('button', { name: 'Rename tag holidays' })).toHaveFocus();
		expect(refreshLibrary).toHaveBeenCalled();
		expect(onchanged).toHaveBeenCalledOnce();

		await userEvent.fill(filterField(), 'xma');
		await expect.element(page.getByText('No tag matches.')).toBeVisible();
	});

	it('announces that a name exists and merges the two tags', async () => {
		vi.mocked(mergeTag).mockResolvedValue({ id: 2, name: 'christmas', pattern_count: 7 });
		await render(TagsCard, { tags: fewTags(), onchanged });

		await page.getByRole('button', { name: 'Rename tag xmas' }).click();
		await expect.element(page.getByRole('button', { name: 'Save' })).toBeVisible();
		await userEvent.fill(nameField(), 'Christmas');

		const hint =
			'“christmas” already exists. Its 3 patterns and the 5 of “xmas” will share that tag.';
		await expect.element(page.getByText(hint)).toBeVisible();
		await expect.element(nameField()).toHaveAccessibleDescription(hint);
		await expect.element(nameField()).not.toHaveAttribute('aria-invalid');
		await page.getByRole('button', { name: 'Merge' }).click();

		await expect.element(rows().last()).toHaveTextContent('christmas 7 patterns');
		expect(rows().elements()).toHaveLength(2);
		expect(mergeTag).toHaveBeenCalledWith(3, 2);
		expect(renameTag).not.toHaveBeenCalled();
		expect(toasts.items.at(-1)?.text).toBe('“xmas” merged into “christmas”');
	});

	it('names single patterns in the hint', async () => {
		setLocale('de');
		const tags = fewTags().map((tag) => ({ ...tag, pattern_count: 1 }));
		await render(TagsCard, { tags, onchanged });

		await page.getByRole('button', { name: 'Tag xmas umbenennen' }).click();
		await userEvent.fill(page.getByRole('textbox', { name: 'Name des Tags' }), 'christmas');

		await expect
			.element(
				page.getByText(
					'„christmas“ gibt es schon. Das eine Motiv davon und das eine von „xmas“ teilen sich dann diesen Tag.'
				)
			)
			.toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Zusammenlegen' })).toBeVisible();
	});

	it('changes only the case without offering a merge', async () => {
		vi.mocked(renameTag).mockResolvedValue({ id: 1, name: 'Baby', pattern_count: 1 });
		await render(TagsCard, { tags: fewTags(), onchanged });

		await page.getByRole('button', { name: 'Rename tag baby' }).click();
		await userEvent.fill(nameField(), 'Baby');
		await page.getByRole('button', { name: 'Save' }).click();

		await expect.element(rows().first()).toHaveTextContent('Baby 1 pattern');
		expect(renameTag).toHaveBeenCalledWith(1, 'Baby');
	});

	it('drops the change on Escape and gives the focus back', async () => {
		await render(TagsCard, { tags: fewTags(), onchanged });

		await page.getByRole('button', { name: 'Rename tag baby' }).click();
		await userEvent.fill(nameField(), 'kids');
		await userEvent.keyboard('{Escape}');

		await expect.element(nameField()).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: 'Rename tag baby' })).toHaveFocus();
		expect(renameTag).not.toHaveBeenCalled();
	});

	it('keeps the row in edit state and shows why saving failed', async () => {
		vi.mocked(renameTag).mockRejectedValue(new ApiFailure(undefined, 500));
		await render(TagsCard, { tags: fewTags(), onchanged });

		await page.getByRole('button', { name: 'Rename tag baby' }).click();
		await userEvent.fill(nameField(), 'kids');
		await page.getByRole('button', { name: 'Save' }).click();

		await expect.element(page.getByText('Something went wrong. Please try again.')).toBeVisible();
		await expect.element(nameField()).toHaveValue('kids');
		await expect.element(nameField()).toHaveAttribute('aria-invalid', 'true');
		expect(onchanged).not.toHaveBeenCalled();

		await userEvent.fill(nameField(), 'kids 2');
		await expect.element(nameField()).not.toHaveAttribute('aria-invalid');
	});

	it('asks for the tags again when another tab took the name', async () => {
		vi.mocked(renameTag).mockRejectedValue(
			new ApiFailure({ error: { code: 'tag_exists', params: {} } }, 409)
		);
		const { rerender } = await render(TagsCard, { tags: fewTags(), onchanged });

		await page.getByRole('button', { name: 'Rename tag baby' }).click();
		await userEvent.fill(nameField(), 'kids');
		await page.getByRole('button', { name: 'Save' }).click();
		await expect.element(page.getByText('This tag already exists.')).toBeVisible();
		expect(onchanged).toHaveBeenCalledOnce();

		await rerender({ tags: [...fewTags(), { id: 9, name: 'kids', pattern_count: 2 }] });
		await expect.element(page.getByRole('button', { name: 'Merge' })).toBeVisible();
	});

	it('asks before deleting and drops the tag', async () => {
		vi.mocked(deleteTag).mockResolvedValue();
		await render(TagsCard, { tags: fewTags(), onchanged });

		await page.getByRole('button', { name: 'Delete tag xmas' }).click();
		const dialog = page.getByRole('dialog', { name: 'Delete tag “xmas”?' });
		await expect
			.element(dialog.getByText('5 patterns have this tag. They stay in the library without it.'))
			.toBeVisible();
		await dialog.getByRole('button', { name: 'Delete tag' }).click();

		await expect.element(dialog).not.toBeInTheDocument();
		expect(deleteTag).toHaveBeenCalledWith(3);
		expect(rows().elements()).toHaveLength(2);
		expect(refreshLibrary).toHaveBeenCalled();
	});

	it('drops a tag the server no longer knows, but keeps it after another failure', async () => {
		vi.mocked(deleteTag)
			.mockRejectedValueOnce(new ApiFailure(undefined, 500))
			.mockRejectedValueOnce(new ApiFailure(undefined, 404));
		await render(TagsCard, { tags: fewTags(), onchanged });

		for (const remaining of [3, 2]) {
			await page.getByRole('button', { name: 'Delete tag xmas' }).click();
			await page.getByRole('dialog').getByRole('button', { name: 'Delete tag' }).click();
			await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
			expect(rows().elements()).toHaveLength(remaining);
			expect(toasts.items.at(-1)?.tone).toBe('danger');
		}
	});

	it('shows every tag on the phone and merges through a sheet', async () => {
		await page.viewport(390, 844);
		vi.mocked(mergeTag).mockResolvedValue({ id: 2, name: 'christmas', pattern_count: 8 });
		await render(TagsCard, { tags: manyTags(), onchanged });
		expect(rows().elements()).toHaveLength(15);

		await page.getByRole('button', { name: 'Rename tag xmas' }).click();
		const sheet = page.getByRole('dialog', { name: 'Rename “xmas”' });
		await expect
			.element(sheet.getByText('All 5 patterns with this tag get the new name.'))
			.toBeVisible();
		await expect.element(sheet.getByRole('button', { name: 'Save name' })).toBeVisible();
		await userEvent.fill(sheet.getByRole('textbox', { name: 'Tag name' }), 'christmas');
		await expect.element(sheet.getByText(/^“christmas” already exists/)).toBeVisible();
		await sheet.getByRole('button', { name: 'Merge tags' }).click();

		await expect.element(sheet).not.toBeInTheDocument();
		expect(mergeTag).toHaveBeenCalledWith(3, 2);
		expect(rows().elements()).toHaveLength(14);
	});
});
