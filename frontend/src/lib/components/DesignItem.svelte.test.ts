import { page, userEvent } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import DesignItem from './DesignItem.svelte';
import { instructionFixture } from './instruction.fixture.js';

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

function file(id: number, format: string, preferred = false): FileOut {
	return {
		id,
		name: `HB_eiche_100.${format.toLowerCase()}`,
		format,
		kind: 'embroidery',
		companion_ids: [],
		archive_name: null,
		is_preferred: preferred,
		is_added: false,
		can_rename: false,
		size_bytes: 42 * 1024,
		download_url: `/api/files/${id}/download`
	};
}

const oakLeaf: DesignOut = {
	id: 1,
	name: 'Oak leaf 10x10',
	comment: '',
	pattern_title: '',
	width_mm: 94,
	height_mm: 98,
	stitch_count: 11204,
	color_count: 4,
	formats: ['EXP', 'PES', 'JEF', 'DST'],
	missing_formats: [],
	duplicate_formats: [],
	needs_look: false,
	likely_match_design_id: null,
	instructions: [],
	image_id: 3,
	thumb_url: 'data:image/gif;base64,R0lGODlhAQABAAAAACw=',
	files: [file(11, 'EXP', true), file(12, 'PES'), file(13, 'JEF'), file(14, 'DST')]
};

describe('DesignItem', () => {
	it('shows the measurements on one line and the stitches on the next', async () => {
		await render(DesignItem, { design: oakLeaf });

		await expect.element(page.getByRole('heading', { name: 'Oak leaf 10x10' })).toBeVisible();
		await expect.element(page.getByText('9.4 x 9.8 cm · 4 colors')).toBeVisible();
		await expect.element(page.getByText('11,204 stitches')).toBeVisible();
	});

	it('joins the companions of an EXP to it, up to the last one', async () => {
		const companion = (id: number, name: string): FileOut => ({
			...file(id, 'EXP'),
			name,
			format: null,
			kind: 'other'
		});
		const exp = { ...file(11, 'EXP', true), companion_ids: [21, 22], archive_name: 'Oak_EXP.zip' };
		const files = [exp, companion(21, 'oak.inf'), companion(22, 'oak.bmp'), file(12, 'PES')];
		const { container } = await render(DesignItem, { design: { ...oakLeaf, files } });

		const connectorOf = (row: Element) => row.querySelector('.connector')?.classList;
		const [expRow, infRow, bmpRow, pesRow] = container.querySelectorAll('.file-row');
		expect(connectorOf(expRow)).toBeUndefined();
		expect(connectorOf(infRow)).toContain('middle');
		expect(connectorOf(bmpRow)).toContain('last');
		expect(connectorOf(pesRow)).toBeUndefined();
	});

	it('lists the instructions of the design last', async () => {
		const pdf = instructionFixture(21, 'HB_eiche_100.pdf');
		await render(DesignItem, { design: { ...oakLeaf, instructions: [pdf] } });

		await expect
			.element(page.getByRole('listitem').last())
			.toHaveTextContent('PDF HB_eiche_100.pdf 210 KB');
		await expect
			.element(page.getByRole('link', { name: 'Open HB_eiche_100.pdf' }))
			.toHaveAttribute('href', '/api/files/21/view');
	});

	it('leaves out measurements it does not know', async () => {
		await render(DesignItem, {
			design: { ...oakLeaf, width_mm: null, height_mm: null, color_count: 1, stitch_count: null }
		});

		await expect.element(page.getByText('1 color', { exact: true })).toBeVisible();
		await expect.element(page.getByText(/stitch/)).not.toBeInTheDocument();
	});

	it('renames the design in place', async () => {
		const onrename = vi.fn();
		const onrenameend = vi.fn();
		await render(DesignItem, { design: oakLeaf, onrename, onrenameend });

		await page.getByRole('button', { name: 'Rename design' }).click();
		const field = page.getByRole('textbox', { name: 'Rename design' });
		await expect.element(field).toHaveFocus();
		await userEvent.keyboard('Oak small{Enter}');

		expect(onrename).toHaveBeenLastCalledWith('Oak small');
		expect(onrenameend).toHaveBeenCalledOnce();
		await expect.element(field).not.toBeInTheDocument();
	});

	it('gives focus back to the name once she renamed it by keyboard', async () => {
		await render(DesignItem, { design: oakLeaf, onrename: vi.fn() });

		await page.getByRole('button', { name: 'Rename design' }).click();
		await userEvent.keyboard('{Escape}');

		await expect.element(page.getByRole('heading', { name: 'Oak leaf 10x10' })).toHaveFocus();
	});

	it('offers the actions of each file', async () => {
		const onselect = vi.fn();
		await render(DesignItem, {
			design: oakLeaf,
			fileActions: (entry: FileOut) => [{ label: `Delete ${entry.name}`, onselect }]
		});

		await page.getByRole('button', { name: 'Actions for HB_eiche_100.pes' }).click();
		await page.getByRole('menuitem', { name: 'Delete HB_eiche_100.pes' }).click();

		expect(onselect).toHaveBeenCalledOnce();
	});

	it('adds a comment under the design', async () => {
		const oncomment = vi.fn();
		const oncommentstart = vi.fn();
		const oncommentend = vi.fn();
		await render(DesignItem, { design: oakLeaf, oncomment, oncommentstart, oncommentend });

		await page.getByRole('button', { name: 'Add comment' }).click();
		const field = page.getByRole('textbox', { name: 'Comment on Oak leaf 10x10' });
		await expect.element(field).toHaveFocus();
		await expect.element(field).toHaveAttribute('maxlength', '2000');
		expect(oncommentstart).toHaveBeenCalledOnce();
		await userEvent.keyboard('Tear-away');
		await userEvent.tab();

		expect(oncomment).toHaveBeenLastCalledWith('Tear-away');
		expect(oncommentend).toHaveBeenCalledOnce();
	});

	it('shows the field of a design that has a comment', async () => {
		await render(DesignItem, {
			design: { ...oakLeaf, comment: 'Tear-away' },
			comment: 'Tear-away',
			oncomment: vi.fn()
		});

		await expect
			.element(page.getByRole('textbox', { name: 'Comment on Oak leaf 10x10' }))
			.toHaveValue('Tear-away');
		await expect.element(page.getByRole('button', { name: 'Add comment' })).not.toBeInTheDocument();
	});

	it('shows the comment as text when it cannot be edited', async () => {
		await render(DesignItem, { design: { ...oakLeaf, comment: 'Tear-away' } });

		await expect.element(page.getByText('Tear-away')).toBeVisible();
		await expect.element(page.getByRole('textbox')).not.toBeInTheDocument();
	});
});
