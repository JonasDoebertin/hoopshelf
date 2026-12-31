import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { components } from '#lib/api/schema.js';
import { instructionFixture } from '#lib/components/instruction.fixture.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { fileActions } from './file-actions.js';

type FileOut = components['schemas']['FileOut'];

const exp: FileOut = {
	id: 1,
	name: 'Fox.exp',
	format: 'EXP',
	kind: 'embroidery',
	companion_ids: [],
	archive_name: null,
	is_preferred: true,
	is_added: false,
	can_rename: false,
	size_bytes: 1024,
	download_url: '/api/files/1/download'
};

function downloadLabel(file: FileOut) {
	const actions = fileActions(file, {
		canMoveToDesign: false,
		inDesign: true,
		onmovetodesign: vi.fn(),
		onleavedesign: vi.fn(),
		onrename: vi.fn(),
		ondelete: vi.fn()
	});
	return actions.find(({ href }) => href === file.download_url)?.label;
}

describe('fileActions', () => {
	beforeEach(() => setLocale('en'));

	it('downloads a file on its own', () => {
		expect(downloadLabel(exp)).toBe('Download file');
	});

	it('says that an EXP with companions downloads as a ZIP', () => {
		const withCompanions = { ...exp, companion_ids: [2, 3], archive_name: 'Fox_EXP.zip' };

		expect(downloadLabel(withCompanions)).toBe('Download 3 files as ZIP');
		setLocale('de');
		expect(downloadLabel(withCompanions)).toBe('3 Dateien als ZIP herunterladen');
	});

	const labels = (file: FileOut, place: { canMoveToDesign: boolean; inDesign: boolean }) =>
		fileActions(file, {
			...place,
			onmovetodesign: vi.fn(),
			onleavedesign: vi.fn(),
			onrename: vi.fn(),
			ondelete: vi.fn()
		}).map(({ label }) => label);

	it('offers to open a PDF and to move it to the whole pattern', () => {
		const pdf = instructionFixture(4, 'Fox.pdf');

		expect(labels(pdf, { canMoveToDesign: true, inDesign: true })).toEqual([
			'Open',
			'Move to design…',
			'Move to the whole pattern',
			'Rename…',
			'Download file',
			'Delete file'
		]);
	});

	it('only downloads a document the browser cannot show', () => {
		const docx = instructionFixture(5, 'Fox.docx');

		expect(labels(docx, { canMoveToDesign: true, inDesign: false })).toEqual([
			'Move to design…',
			'Rename…',
			'Download file',
			'Delete file'
		]);
	});

	it('renames only what does not download under the name of its design', () => {
		expect(labels(exp, { canMoveToDesign: false, inDesign: true })).not.toContain('Rename…');
	});
});
