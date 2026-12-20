import { page, userEvent } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Dialog from './Dialog.svelte';

const props = {
	open: true,
	title: 'Delete “Christmas Gnome”?',
	text: 'The pattern, its 2 designs, 9 files and the original ZIP are deleted. This can’t be undone.',
	confirmLabel: 'Delete pattern',
	cancelLabel: 'Cancel',
	tone: 'danger' as const
};

function addOpener(): HTMLButtonElement {
	const opener = document.createElement('button');
	opener.textContent = 'Delete';
	document.body.append(opener);
	opener.focus();
	return opener;
}

describe('Dialog', () => {
	afterEach(() => {
		document.body.querySelectorAll('button').forEach((button) => button.remove());
	});

	it('is a modal dialog named by its title and described by its text', async () => {
		await render(Dialog, props);

		const dialog = page.getByRole('dialog', { name: props.title });
		await expect.element(dialog).toBeVisible();
		await expect.element(dialog).toHaveAccessibleDescription(props.text);
	});

	it('closes on Escape and reports the cancellation', async () => {
		const oncancel = vi.fn();
		await render(Dialog, { ...props, oncancel });

		await expect.element(page.getByRole('dialog')).toBeVisible();
		await userEvent.keyboard('{Escape}');

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(oncancel).toHaveBeenCalledOnce();
	});

	it('keeps focus inside while tabbing', async () => {
		await render(Dialog, props);

		const cancel = page.getByRole('button', { name: 'Cancel' });
		const confirm = page.getByRole('button', { name: 'Delete pattern' });
		await expect.element(cancel).toHaveFocus();

		await userEvent.keyboard('{Tab}');
		await expect.element(confirm).toHaveFocus();
		await userEvent.keyboard('{Tab}');
		await expect.element(cancel).toHaveFocus();
		await userEvent.keyboard('{Shift>}{Tab}{/Shift}');
		await expect.element(confirm).toHaveFocus();
	});

	it('returns focus to the opener when it closes', async () => {
		const opener = addOpener();
		await render(Dialog, props);

		await expect.element(page.getByRole('button', { name: 'Cancel' })).toHaveFocus();
		await userEvent.keyboard('{Escape}');

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(document.activeElement).toBe(opener);
	});

	it('runs the confirm handler', async () => {
		const onconfirm = vi.fn();
		await render(Dialog, { ...props, onconfirm });

		await page.getByRole('button', { name: 'Delete pattern' }).click();

		expect(onconfirm).toHaveBeenCalledOnce();
	});
});
