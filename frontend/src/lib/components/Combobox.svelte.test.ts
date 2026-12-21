import { page, userEvent } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Combobox from './Combobox.svelte';

const categories = [
	{ id: 1, name: 'Animals' },
	{ id: 2, name: 'Fonts' },
	{ id: 3, name: 'Kids' },
	{ id: 4, name: 'Seasons' }
];

async function renderCombobox(overrides: Record<string, unknown> = {}) {
	const onselect = vi.fn();
	const oncreate = vi.fn();
	await render(Combobox, {
		label: 'Category',
		value: null,
		options: categories,
		createLabel: (name: string) => `Create category “${name}”`,
		onselect,
		oncreate,
		...overrides
	});
	return { onselect, oncreate, input: page.getByRole('combobox', { name: 'Category' }) };
}

describe('Combobox', () => {
	it('offers to create what she typed when nothing matches and creates it on Enter', async () => {
		const { oncreate, onselect, input } = await renderCombobox();

		await input.click();
		await userEvent.keyboard('Chr');

		await expect.element(page.getByRole('option', { name: 'Create category “Chr”' })).toBeVisible();
		await expect.element(page.getByRole('option', { name: 'Seasons' })).not.toBeInTheDocument();
		await userEvent.keyboard('{Enter}');

		expect(oncreate).toHaveBeenCalledExactlyOnceWith('Chr');
		expect(onselect).not.toHaveBeenCalled();
		await expect.element(page.getByRole('listbox')).not.toBeInTheDocument();
	});

	it('filters the options and picks one with the arrow keys', async () => {
		const { onselect, input } = await renderCombobox();

		await input.click();
		await userEvent.keyboard('on');
		await expect.element(page.getByRole('option')).toHaveLength(3);
		await userEvent.keyboard('{ArrowDown}{Enter}');

		expect(onselect).toHaveBeenCalledExactlyOnceWith({ id: 4, name: 'Seasons' });
	});

	it('picks the first match on Enter and offers to create after the matches', async () => {
		const { oncreate, onselect, input } = await renderCombobox();

		await input.click();
		await userEvent.keyboard('Sea');
		await expect.element(page.getByRole('option')).toHaveLength(2);
		await expect.element(page.getByRole('option').nth(0)).toHaveTextContent('Seasons');
		await expect
			.element(page.getByRole('option').nth(1))
			.toHaveTextContent('Create category “Sea”');
		await userEvent.keyboard('{Enter}');

		expect(onselect).toHaveBeenCalledExactlyOnceWith({ id: 4, name: 'Seasons' });
		expect(oncreate).not.toHaveBeenCalled();
	});

	it('does not offer to create a name that exists already', async () => {
		const { input } = await renderCombobox();

		await input.click();
		await userEvent.keyboard('kids');

		await expect.element(page.getByRole('option', { name: 'Kids' })).toBeVisible();
		await expect
			.element(page.getByRole('option', { name: /Create category/ }))
			.not.toBeInTheDocument();
	});

	it('shows the chosen option and restores it on Escape', async () => {
		const { input } = await renderCombobox({ value: { id: 4, name: 'Seasons' } });

		await expect.element(input).toHaveValue('Seasons');
		await input.click();
		await userEvent.keyboard('{Control>}a{/Control}Xmas');
		await userEvent.keyboard('{Escape}');

		await expect.element(input).toHaveValue('Seasons');
	});

	it('picks an option with a click', async () => {
		const { onselect, input } = await renderCombobox();

		await input.click();
		await page.getByRole('option', { name: 'Kids' }).click();

		expect(onselect).toHaveBeenCalledExactlyOnceWith({ id: 3, name: 'Kids' });
	});

	it('offers to clear the choice first and clears it', async () => {
		const onclear = vi.fn();
		const { onselect, input } = await renderCombobox({
			value: { id: 4, name: 'Seasons' },
			noneLabel: 'No category',
			onclear
		});

		await input.click();
		await expect.element(page.getByRole('option').first()).toHaveTextContent('No category');
		await page.getByRole('option', { name: 'No category' }).click();

		expect(onclear).toHaveBeenCalledOnce();
		expect(onselect).not.toHaveBeenCalled();
	});

	it('leaves out the empty choice while she types', async () => {
		const { input } = await renderCombobox({ noneLabel: 'No category', onclear: vi.fn() });

		await input.click();
		await userEvent.keyboard('Sea');

		await expect.element(page.getByRole('option', { name: 'No category' })).not.toBeInTheDocument();
	});
});
