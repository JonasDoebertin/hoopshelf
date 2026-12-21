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

describe('Dialog', () => {
	let opener: HTMLButtonElement | undefined;

	function addOpener(): HTMLButtonElement {
		opener = document.createElement('button');
		opener.textContent = 'Delete';
		document.body.append(opener);
		opener.focus();
		return opener;
	}

	afterEach(async () => {
		opener?.remove();
		opener = undefined;
		await page.viewport(1280, 720);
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

	it('closes on a click on the backdrop', async () => {
		const oncancel = vi.fn();
		await render(Dialog, { ...props, oncancel });
		await expect.element(page.getByRole('dialog')).toBeVisible();

		await userEvent.click(page.elementLocator(document.body), {
			position: { x: 5, y: 5 },
			force: true
		});

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(oncancel).toHaveBeenCalledOnce();
	});

	it('stays open when a drag starts inside and ends on the backdrop', async () => {
		const oncancel = vi.fn();
		await render(Dialog, { ...props, oncancel });
		const dialog = page.getByRole('dialog').element();
		const title = page.getByRole('heading', { name: props.title }).element();

		title.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
		dialog.dispatchEvent(new MouseEvent('click', { bubbles: true }));

		await expect.element(page.getByRole('dialog')).toBeVisible();
		expect(oncancel).not.toHaveBeenCalled();
	});

	it('closes when its open state turns false without reporting a cancellation', async () => {
		const oncancel = vi.fn();
		const screen = await render(Dialog, { ...props, oncancel });
		await expect.element(page.getByRole('dialog')).toBeVisible();

		await screen.rerender({ open: false });
		await new Promise((resolve) => setTimeout(resolve, 50));

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(oncancel).not.toHaveBeenCalled();
	});

	it('scrolls its content on a short viewport', async () => {
		await page.viewport(800, 200);
		await render(Dialog, props);

		const dialog = page.getByRole('dialog').element();
		await expect.element(page.getByRole('dialog')).toBeVisible();
		expect(dialog.clientHeight).toBeLessThanOrEqual(168);
		expect(dialog.scrollHeight).toBeGreaterThan(dialog.clientHeight);
	});

	it('stays open while the confirmed action runs', async () => {
		const oncancel = vi.fn();
		await render(Dialog, { ...props, confirming: true, oncancel });
		await expect.element(page.getByRole('dialog')).toBeVisible();

		await userEvent.keyboard('{Escape}');
		await page.getByRole('button', { name: 'Cancel' }).click();
		await userEvent.click(page.elementLocator(document.body), {
			position: { x: 5, y: 5 },
			force: true
		});

		await expect.element(page.getByRole('dialog')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Delete pattern' })).toBeDisabled();
		expect(oncancel).not.toHaveBeenCalled();
	});

	it('runs the confirm handler', async () => {
		const onconfirm = vi.fn();
		await render(Dialog, { ...props, onconfirm });

		await page.getByRole('button', { name: 'Delete pattern' }).click();

		expect(onconfirm).toHaveBeenCalledOnce();
	});
});
