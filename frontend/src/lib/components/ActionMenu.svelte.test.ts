import { page, userEvent } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import ActionMenu from './ActionMenu.svelte';

function menuItems() {
	return [
		{ label: 'Rename design', onselect: vi.fn() },
		{ label: 'Download file', onselect: vi.fn() },
		{ label: 'Delete file', tone: 'danger' as const, onselect: vi.fn() }
	];
}

describe('ActionMenu', () => {
	it('opens with Enter, moves with arrow keys and runs the item handler', async () => {
		const items = menuItems();
		await render(ActionMenu, { label: 'File actions', items });

		const trigger = page.getByRole('button', { name: 'File actions' });
		await expect.element(trigger).toHaveAttribute('aria-expanded', 'false');
		(trigger.element() as HTMLElement).focus();
		await userEvent.keyboard('{Enter}');

		await expect.element(page.getByRole('menu')).toBeVisible();
		await expect.element(trigger).toHaveAttribute('aria-expanded', 'true');
		await expect.element(page.getByRole('menuitem', { name: 'Rename design' })).toHaveFocus();

		await userEvent.keyboard('{ArrowDown}');
		await expect.element(page.getByRole('menuitem', { name: 'Download file' })).toHaveFocus();
		await userEvent.keyboard('{ArrowUp}{ArrowUp}');
		await expect.element(page.getByRole('menuitem', { name: 'Delete file' })).toHaveFocus();
		await userEvent.keyboard('{ArrowDown}{ArrowDown}');
		await expect.element(page.getByRole('menuitem', { name: 'Download file' })).toHaveFocus();

		await userEvent.keyboard('{Enter}');

		expect(items[1].onselect).toHaveBeenCalledOnce();
		expect(items[0].onselect).not.toHaveBeenCalled();
		await expect.element(page.getByRole('menu')).not.toBeInTheDocument();
		await expect.element(trigger).toHaveFocus();
	});

	it('closes on Escape and returns focus to the trigger', async () => {
		await render(ActionMenu, { label: 'File actions', items: menuItems() });

		const trigger = page.getByRole('button', { name: 'File actions' });
		await trigger.click();
		await expect.element(page.getByRole('menu')).toBeVisible();
		await userEvent.keyboard('{Escape}');

		await expect.element(page.getByRole('menu')).not.toBeInTheDocument();
		await expect.element(trigger).toHaveFocus();
	});

	it('closes on a click outside', async () => {
		const outside = document.createElement('button');
		outside.textContent = 'Outside';
		document.body.append(outside);
		await render(ActionMenu, { label: 'File actions', items: menuItems() });

		await page.getByRole('button', { name: 'File actions' }).click();
		await expect.element(page.getByRole('menu')).toBeVisible();
		await page.getByRole('button', { name: 'Outside' }).click();

		await expect.element(page.getByRole('menu')).not.toBeInTheDocument();
		outside.remove();
	});

	it('jumps to the first and last item with Home and End', async () => {
		await render(ActionMenu, { label: 'File actions', items: menuItems() });

		await page.getByRole('button', { name: 'File actions' }).click();
		await userEvent.keyboard('{End}');
		await expect.element(page.getByRole('menuitem', { name: 'Delete file' })).toHaveFocus();
		await userEvent.keyboard('{Home}');
		await expect.element(page.getByRole('menuitem', { name: 'Rename design' })).toHaveFocus();
	});
});
