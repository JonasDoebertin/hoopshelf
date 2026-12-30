import { page, userEvent } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import MoveFileSheet from '#lib/features/editor/MoveFileSheet.svelte';
import DesignPicker from './DesignPicker.svelte';
import type { DesignPickerProps } from './design-picker.js';

type DesignOut = components['schemas']['DesignOut'];

function design(id: number, name: string): DesignOut {
	return {
		id,
		name,
		comment: '',
		pattern_title: '',
		width_mm: 60,
		height_mm: 60,
		stitch_count: 300,
		color_count: 1,
		formats: ['PES'],
		missing_formats: [],
		duplicate_formats: [],
		needs_look: false,
		likely_match_design_id: null,
		instructions: [],
		image_id: null,
		thumb_url: null,
		files: []
	};
}

const tulip = design(1, 'Tulip');
const rose = design(2, 'Rose');
const roseLarge = design(3, 'Rose large');
const daisy = design(4, 'Daisy');
const flowers = [tulip, rose, roseLarge, daisy];

function props(overrides: Partial<DesignPickerProps> = {}) {
	return {
		title: 'Move “Tulip.pes” to…',
		designs: flowers,
		nameOf: (entry: DesignOut) => entry.name,
		currentDesignId: tulip.id,
		onchoose: vi.fn(),
		...overrides
	} satisfies DesignPickerProps;
}

const filter = () => page.getByRole('combobox', { name: 'Filter designs' });
const option = (name: string) => page.getByRole('option', { name, exact: true });
const selectedOption = (name?: RegExp) => page.getByRole('option', { name, selected: true });

describe('DesignPicker', () => {
	it('moves through the options with the arrow keys and skips the current design', async () => {
		const picker = props();
		await render(DesignPicker, picker);

		await filter().click();
		await expect
			.element(page.getByRole('option', { name: /Tulip/ }))
			.toHaveAttribute('aria-disabled', 'true');
		await expect.element(selectedOption(/^Daisy/)).toBeVisible();

		await userEvent.keyboard('{ArrowDown}{ArrowDown}{ArrowDown}');
		await expect.element(selectedOption(/^Other files/)).toBeVisible();
		await userEvent.keyboard('{ArrowDown}');
		await expect.element(selectedOption(/^Daisy/)).toBeVisible();
		await userEvent.keyboard('{ArrowUp}{Enter}');

		expect(picker.onchoose).toHaveBeenCalledExactlyOnceWith('other');
	});

	it('never chooses the current design', async () => {
		const picker = props();
		await render(DesignPicker, picker);

		await page.getByRole('option', { name: /Tulip/ }).click({ force: true });
		await filter().fill('Tul');
		await expect.element(selectedOption(/^Other files/)).toBeVisible();

		expect(picker.onchoose).not.toHaveBeenCalled();
	});

	it('chooses the design whose name she typed in full on Enter', async () => {
		const picker = props({ likelyMatchId: roseLarge.id, likelyMatchNote: 'PES missing' });
		await render(DesignPicker, picker);

		await filter().click();
		await userEvent.keyboard('rose{Enter}');

		expect(picker.onchoose).toHaveBeenCalledExactlyOnceWith(rose.id);
	});

	it('says when no design matches and offers no other files for a file from there', async () => {
		await render(DesignPicker, props({ currentDesignId: null }));

		await expect.element(page.getByRole('option')).toHaveLength(4);
		await filter().fill('Lily');

		await expect.element(page.getByText('No design matches.')).toBeVisible();
		await expect.element(page.getByRole('option')).not.toBeInTheDocument();
	});

	it('offers the whole pattern last for an instruction', async () => {
		const picker = props({ forInstruction: true });
		await render(DesignPicker, picker);

		await expect
			.element(page.getByRole('option').last())
			.toHaveTextContent('Whole pattern for all designs');
		await page.getByRole('option', { name: /^Whole pattern/ }).click();

		expect(picker.onchoose).toHaveBeenCalledExactlyOnceWith('other');
	});

	it('highlights only what the sheet will move to', async () => {
		const picker = props({ selecting: true, selected: roseLarge.id, focusFilter: false });
		await render(DesignPicker, picker);

		await expect.element(selectedOption(/^Rose large/)).toBeVisible();
		await option('Daisy').hover();
		await expect.element(selectedOption(/^Rose large/)).toBeVisible();

		await filter().fill('Dai');
		await expect.element(selectedOption()).not.toBeInTheDocument();

		await userEvent.keyboard('{ArrowDown}');
		expect(picker.onchoose).toHaveBeenLastCalledWith(daisy.id);
	});
});

describe('MoveFileSheet', () => {
	it('names the highlighted design on its move button', async () => {
		await render(MoveFileSheet, {
			...props({ likelyMatchId: roseLarge.id, likelyMatchNote: 'PES missing' }),
			onmove: vi.fn(),
			onclose: vi.fn()
		});
		const sheet = page.getByRole('dialog', { name: 'Move to design' });

		await expect
			.element(sheet.getByRole('option', { name: /^Rose large/, selected: true }))
			.toBeVisible();
		await expect.element(sheet.getByRole('button', { name: 'Move to Rose large' })).toBeVisible();

		await sheet.getByRole('option', { name: 'Daisy' }).hover();
		await expect
			.element(sheet.getByRole('option', { name: /^Rose large/, selected: true }))
			.toBeVisible();

		await sheet.getByRole('option', { name: 'Daisy' }).click();
		await expect
			.element(sheet.getByRole('option', { name: /^Daisy/, selected: true }))
			.toBeVisible();
		await expect.element(sheet.getByRole('button', { name: 'Move to Daisy' })).toBeVisible();
	});

	it('moves an instruction to the whole pattern', async () => {
		const onmove = vi.fn();
		await render(MoveFileSheet, { ...props({ forInstruction: true }), onmove, onclose: vi.fn() });

		await page.getByRole('option', { name: /^Whole pattern/ }).click();
		await page.getByRole('button', { name: 'Move to the whole pattern' }).click();

		expect(onmove).toHaveBeenCalledExactlyOnceWith('other');
	});
});
