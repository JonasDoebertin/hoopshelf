import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { instructionFixture } from './instruction.fixture.js';
import InstructionList from './InstructionList.svelte';

const manual = instructionFixture(1, 'Manual.pdf');
const threads = instructionFixture(2, 'Threads.pdf');
const tips = instructionFixture(3, 'Tips.docx');

describe('InstructionList', () => {
	beforeEach(() => setLocale('en'));

	it('shows the first page of up to two instructions', async () => {
		await render(InstructionList, { instructions: [manual, threads] });

		await expect.element(page.getByRole('article')).toHaveLength(2);
	});

	it('lists three instructions in compact rows', async () => {
		await render(InstructionList, { instructions: [manual, threads, tips] });

		await expect.element(page.getByRole('article')).not.toBeInTheDocument();
		await expect.element(page.getByRole('listitem')).toHaveLength(3);
		await expect
			.element(page.getByRole('listitem').first())
			.toHaveTextContent('Manual.pdf PDF · 2 pages');
		const open = page.getByRole('link', { name: 'Open Manual.pdf' });
		await expect.element(open).toHaveAttribute('target', '_blank');
		await expect
			.element(page.getByRole('link', { name: 'Download Tips.docx' }))
			.toHaveAttribute('download');
	});

	it.each([
		{ form: 'previews', instructions: [manual] },
		{ form: 'rows', instructions: [manual, threads, tips] }
	])('offers the actions of an instruction instead of opening it: $form', async (props) => {
		const onselect = vi.fn();
		await render(InstructionList, {
			instructions: props.instructions,
			actions: ({ name }) => [{ label: `Delete ${name}`, onselect }]
		});

		await page.getByRole('button', { name: 'Actions for Manual.pdf' }).click();
		await page.getByRole('menuitem', { name: 'Delete Manual.pdf' }).click();

		expect(onselect).toHaveBeenCalledOnce();
		await expect.element(page.getByRole('link')).not.toBeInTheDocument();
	});
});
