import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { components } from '#lib/api/schema.js';
import '../../app.css';
import DocumentPreview from './DocumentPreview.svelte';

type Instruction = components['schemas']['InstructionOut'];

const PIXEL = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';

const pdf: Instruction = {
	id: 7,
	name: 'Herbst_Anleitung.pdf',
	format: null,
	kind: 'instruction',
	size_bytes: 1000,
	companion_ids: [],
	archive_name: null,
	is_preferred: false,
	is_added: false,
	can_rename: true,
	download_url: '/api/files/7/download',
	document_type: 'pdf',
	heading: 'Herbstblätter – Stickanleitung',
	page_count: 4,
	view_url: '/api/files/7/view',
	page_preview: { url: PIXEL, width_px: 684, height_px: 968 }
};

const docx: Instruction = {
	...pdf,
	name: 'Wichtel_Anleitung.docx',
	document_type: 'docx',
	heading: 'Weihnachtswichtel – Anleitung',
	page_count: null,
	view_url: null,
	page_preview: null
};

async function renderIn(width: number, instruction: Instruction) {
	const { container } = await render(DocumentPreview, { instruction });
	container.style.width = `${width}px`;
	const pageArea = container.querySelector<HTMLAnchorElement>('a.page');
	if (!pageArea) throw new Error('the page area is missing');
	return { container, pageArea, sheet: pageArea.firstElementChild as HTMLElement };
}

describe('DocumentPreview', () => {
	it('shows the first page of a PDF across the width, its shape kept', async () => {
		const { pageArea, sheet } = await renderIn(282, pdf);

		const area = pageArea.getBoundingClientRect();
		const drawn = sheet.getBoundingClientRect();
		expect(sheet.tagName).toBe('IMG');
		expect(area.height).toBe(200);
		expect(drawn.width).toBe(208);
		expect(drawn.height).toBeCloseTo((208 * 968) / 684, 0);
		expect(drawn.top - area.top).toBe(20);
		await expect.element(page.getByText(pdf.heading ?? '')).not.toBeInTheDocument();
	});

	it('draws a page at most 228 px wide, in the middle', async () => {
		const { pageArea, sheet } = await renderIn(700, pdf);

		const area = pageArea.getBoundingClientRect();
		const drawn = sheet.getBoundingClientRect();
		expect(drawn.width).toBe(228);
		expect(drawn.left - area.left).toBeCloseTo(area.right - drawn.right, 0);
	});

	it('opens the PDF from the page, for the pointer only', async () => {
		const { pageArea } = await renderIn(300, pdf);

		expect(pageArea.getAttribute('href')).toBe(pdf.view_url);
		expect(pageArea.target).toBe('_blank');
		expect(pageArea.tabIndex).toBe(-1);
		await expect.element(page.getByRole('link')).toHaveAccessibleName('Open Herbst_Anleitung.pdf');
	});

	it('shows the drawn sheet for other documents and downloads them', async () => {
		const { container, pageArea } = await renderIn(300, docx);

		expect(container.querySelector('img')).toBeNull();
		await expect.element(page.getByText('Weihnachtswichtel – Anleitung')).toBeVisible();
		expect(pageArea.getAttribute('href')).toBe(docx.download_url);
		expect(pageArea.hasAttribute('download')).toBe(true);
		expect(getComputedStyle(pageArea).textDecorationLine).toBe('none');
	});

	it('falls back to the drawn sheet when the page cannot be loaded', async () => {
		await renderIn(300, {
			...pdf,
			page_preview: { url: 'data:image/webp;base64,AAAA', width_px: 684, height_px: 968 }
		});

		await expect.element(page.getByText('Herbstblätter – Stickanleitung')).toBeVisible();
	});
});
