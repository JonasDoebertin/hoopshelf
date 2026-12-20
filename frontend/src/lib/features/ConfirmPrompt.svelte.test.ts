import { page, userEvent } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import ConfirmPrompt from './ConfirmPrompt.svelte';

const props = {
	open: true,
	title: 'Delete “Autumn Leaves Set”?',
	text: '6 designs, 27 files and the original ZIP are deleted. This can’t be undone.',
	confirmLabel: 'Delete pattern',
	tone: 'danger' as const
};

describe('ConfirmPrompt', () => {
	let opener: HTMLButtonElement | undefined;

	afterEach(async () => {
		opener?.remove();
		opener = undefined;
		await page.viewport(1280, 720);
	});

	it('shows a bottom sheet on a phone', async () => {
		await page.viewport(390, 844);
		await render(ConfirmPrompt, props);

		const sheet = page.getByRole('dialog', { name: props.title });
		await expect.element(sheet).toBeVisible();
		await expect.element(sheet).toHaveClass(/bottom-sheet/);
	});

	it('shows a dialog from 640 px', async () => {
		await page.viewport(640, 800);
		await render(ConfirmPrompt, props);

		await expect.element(page.getByRole('dialog', { name: props.title })).toHaveClass(/dialog/);
	});

	it('stays open when the viewport crosses the breakpoint', async () => {
		opener = document.createElement('button');
		opener.textContent = 'Delete';
		document.body.append(opener);
		opener.focus();
		await page.viewport(390, 844);
		const oncancel = vi.fn();
		await render(ConfirmPrompt, { ...props, oncancel });
		await expect.element(page.getByRole('dialog')).toHaveClass(/bottom-sheet/);

		await page.viewport(800, 844);

		const dialog = page.getByRole('dialog', { name: props.title });
		await expect.element(dialog).toHaveClass(/dialog/);
		await expect.element(dialog).toBeVisible();
		await new Promise((resolve) => setTimeout(resolve, 50));
		expect(oncancel).not.toHaveBeenCalled();
		await expect.element(page.getByRole('dialog')).toBeInTheDocument();

		await userEvent.keyboard('{Escape}');
		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(oncancel).toHaveBeenCalledOnce();
		expect(document.activeElement).toBe(opener);
	});
});
