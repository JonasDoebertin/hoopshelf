import { page, userEvent } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { instructionFixture } from '#lib/components/instruction.fixture.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import type { Editor } from '#lib/stores/editor.svelte.js';
import RenameFilePrompt from './RenameFilePrompt.svelte';

const field = () => page.getByRole('textbox', { name: 'File name' });

async function show(renameFile: Editor['renameFile']) {
	const onclose = vi.fn();
	await render(RenameFilePrompt, {
		editor: { renameFile } as Editor,
		file: instructionFixture(4, 'Vliestabelle.pdf'),
		onclose
	});
	return onclose;
}

describe('RenameFilePrompt', () => {
	beforeEach(async () => {
		setLocale('en');
		await page.viewport(1280, 900);
	});

	it('renames the file without its extension, which stands beside the field', async () => {
		const renameFile = vi.fn<Editor['renameFile']>(() => Promise.resolve(null));
		const onclose = await show(renameFile);

		await expect.element(field()).toHaveFocus();
		await expect.element(field()).toHaveValue('Vliestabelle');
		await expect.element(field()).toHaveAccessibleDescription('.pdf');
		await field().fill('Stabiliser table');
		await userEvent.keyboard('{Enter}');

		await expect.poll(() => onclose.mock.calls.length).toBe(1);
		expect(renameFile).toHaveBeenCalledExactlyOnceWith(4, 'Stabiliser table');
	});

	it('says at the field why the name was refused, until it changes', async () => {
		const taken = 'Another file in this pattern already has this name.';
		const onclose = await show(() => Promise.resolve({ error: taken }));

		await page.getByRole('button', { name: 'Rename' }).click();
		await expect.element(page.getByText(taken)).toBeVisible();
		await expect.element(field()).toBeInvalid();
		await expect.element(field()).toHaveFocus();

		await field().fill('Another');
		await expect.element(page.getByText(taken)).not.toBeInTheDocument();
		expect(onclose).not.toHaveBeenCalled();
	});

	it('asks for a name before it sends an empty one', async () => {
		const renameFile = vi.fn<Editor['renameFile']>(() => Promise.resolve(null));
		await show(renameFile);

		await field().fill('  ');
		await page.getByRole('button', { name: 'Rename' }).click();

		await expect.element(page.getByText('Enter a name.')).toBeVisible();
		expect(renameFile).not.toHaveBeenCalled();
	});
});
