import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import WindowDropTarget from './WindowDropTarget.svelte';

const zip = new File(['zip'], 'Herbstblaetter_2026.zip', { type: 'application/zip' });

function withFiles(...files: File[]): DataTransfer {
	const dataTransfer = new DataTransfer();
	for (const file of files) dataTransfer.items.add(file);
	return dataTransfer;
}

function drag(type: string, init: DragEventInit = {}) {
	document.body.dispatchEvent(
		new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: withFiles(zip), ...init })
	);
}

const overlay = () => page.getByText('Drop to add to your library');

describe('WindowDropTarget', () => {
	it('invites the drop while files are dragged over the window and hands them over', async () => {
		const onfiles = vi.fn<(files: File[]) => void>();
		await render(WindowDropTarget, { onfiles });

		drag('dragenter');
		await expect.element(overlay()).toBeVisible();
		drag('drop');

		await expect.element(overlay()).not.toBeInTheDocument();
		expect(onfiles.mock.calls[0][0].map((file) => file.name)).toEqual(['Herbstblaetter_2026.zip']);
	});

	it('ignores drags that carry no files', async () => {
		await render(WindowDropTarget, { onfiles: () => {} });

		drag('dragenter', { dataTransfer: new DataTransfer() });

		await expect.element(overlay()).not.toBeInTheDocument();
	});

	it('ignores drags that started in the page', async () => {
		const onfiles = vi.fn<(files: File[]) => void>();
		await render(WindowDropTarget, { onfiles });

		drag('dragstart');
		drag('dragenter');
		drag('drop');
		await expect.element(overlay()).not.toBeInTheDocument();
		expect(onfiles).not.toHaveBeenCalled();

		drag('dragenter');
		await expect.element(overlay()).toBeVisible();
	});

	it('ends the invitation when the drag leaves the window', async () => {
		await render(WindowDropTarget, { onfiles: () => {} });

		drag('dragenter');
		drag('dragenter');
		await expect.element(overlay()).toBeVisible();
		drag('dragleave', { relatedTarget: null });

		await expect.element(overlay()).not.toBeInTheDocument();
	});
});
