import { page, userEvent } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import BottomSheet from './BottomSheet.svelte';

const props = {
	open: true,
	title: 'Delete “Autumn Leaves Set”?',
	text: '6 designs, 27 files and the original ZIP are deleted. This can’t be undone.',
	confirmLabel: 'Delete pattern',
	tone: 'danger' as const,
	onconfirm: () => undefined
};

describe('BottomSheet', () => {
	it('is a modal dialog named by its title and described by its text', async () => {
		await render(BottomSheet, props);

		const sheet = page.getByRole('dialog', { name: props.title });
		await expect.element(sheet).toBeVisible();
		await expect.element(sheet).toHaveAccessibleDescription(props.text);
	});

	it('focuses Cancel first and keeps focus inside', async () => {
		await render(BottomSheet, props);

		const cancel = page.getByRole('button', { name: 'Cancel' });
		await expect.element(cancel).toHaveFocus();
		await userEvent.keyboard('{Tab}');
		await expect.element(page.getByRole('button', { name: 'Delete pattern' })).toHaveFocus();
		await userEvent.keyboard('{Tab}');
		await expect.element(cancel).toHaveFocus();
	});

	it('closes on Escape and reports the cancellation', async () => {
		const oncancel = vi.fn();
		await render(BottomSheet, { ...props, oncancel });

		await expect.element(page.getByRole('dialog')).toBeVisible();
		await userEvent.keyboard('{Escape}');

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(oncancel).toHaveBeenCalledOnce();
	});

	it('offers only Cancel without a confirm handler', async () => {
		await render(BottomSheet, { ...props, onconfirm: undefined });

		await expect.element(page.getByRole('button', { name: 'Cancel' })).toBeVisible();
		await expect
			.element(page.getByRole('button', { name: 'Delete pattern' }))
			.not.toBeInTheDocument();
	});

	it('runs the confirm handler', async () => {
		const onconfirm = vi.fn();
		await render(BottomSheet, { ...props, onconfirm });

		await page.getByRole('button', { name: 'Delete pattern' }).click();

		expect(onconfirm).toHaveBeenCalledOnce();
	});
});
