import { page, userEvent } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import TagInput from './TagInput.svelte';

async function renderTagInput(tags: string[], suggestions: string[] = []) {
	const onchange = vi.fn();
	await render(TagInput, {
		label: 'Tags',
		tags,
		suggestions,
		placeholder: 'Add a tag…',
		onchange
	});
	return { onchange, input: page.getByRole('textbox', { name: 'Tags' }) };
}

describe('TagInput', () => {
	it('adds a tag on Enter', async () => {
		const { onchange, input } = await renderTagInput(['towel']);

		await input.click();
		await userEvent.keyboard('gift{Enter}');

		expect(onchange).toHaveBeenCalledExactlyOnceWith(['towel', 'gift']);
		await expect.element(input).toHaveValue('');
	});

	it('adds a tag on a comma', async () => {
		const { onchange, input } = await renderTagInput(['towel']);

		await input.click();
		await userEvent.keyboard('gift,');

		expect(onchange).toHaveBeenCalledExactlyOnceWith(['towel', 'gift']);
		await expect.element(input).toHaveValue('');
	});

	it('removes the last tag on Backspace in the empty field', async () => {
		const { onchange, input } = await renderTagInput(['towel', 'gift']);

		await input.click();
		await userEvent.keyboard('{Backspace}');

		expect(onchange).toHaveBeenCalledExactlyOnceWith(['towel']);
	});

	it('keeps the tags while Backspace deletes typed text', async () => {
		const { onchange, input } = await renderTagInput(['towel']);

		await input.click();
		await userEvent.keyboard('ba{Backspace}');

		expect(onchange).not.toHaveBeenCalled();
		await expect.element(input).toHaveValue('b');
	});

	it('adds a suggestion on a click', async () => {
		const { onchange } = await renderTagInput(['towel'], ['baby', 'baby shower']);

		await expect.element(page.getByText('Existing:')).toBeVisible();
		await page.getByRole('button', { name: '+ baby', exact: true }).click();

		expect(onchange).toHaveBeenCalledExactlyOnceWith(['towel', 'baby']);
	});

	it('does not add a tag twice', async () => {
		const { onchange, input } = await renderTagInput(['towel'], ['Towel']);

		await expect.element(page.getByText('Existing:')).not.toBeInTheDocument();
		await input.click();
		await userEvent.keyboard('TOWEL{Enter}');

		expect(onchange).not.toHaveBeenCalled();
	});

	it('removes a tag with its remove button', async () => {
		const { onchange } = await renderTagInput(['towel', 'gift']);

		await page.getByRole('button', { name: 'Remove towel' }).click();

		expect(onchange).toHaveBeenCalledExactlyOnceWith(['gift']);
	});
});
