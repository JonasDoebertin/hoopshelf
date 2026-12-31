import { afterEach, describe, expect, it } from 'vitest';
import type { components } from '#lib/api/schema.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { designChips, designIssue, isLoneFlagged, isOnlyFile } from './design-status.js';

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

function file(id: number, format: string): FileOut {
	return {
		id,
		name: `Rose.${format.toLowerCase()}`,
		format,
		kind: 'embroidery',
		companion_ids: [],
		archive_name: null,
		is_preferred: false,
		is_added: false,
		can_rename: false,
		size_bytes: 1024,
		download_url: `/api/files/${id}/download`
	};
}

function lacking(missing_formats: string[]): DesignOut {
	return {
		id: 1,
		name: 'Rose',
		comment: '',
		pattern_title: '',
		width_mm: null,
		height_mm: null,
		stitch_count: null,
		color_count: null,
		formats: ['PES', 'JEF'],
		missing_formats,
		duplicate_formats: [],
		needs_look: true,
		likely_match_design_id: null,
		instructions: [],
		image_id: null,
		thumb_url: null,
		files: [file(1, 'PES'), file(2, 'JEF')]
	};
}

/** A design whose EXP has an INF that belongs to it. */
function withCompanion(...others: FileOut[]): DesignOut {
	const exp = { ...file(1, 'EXP'), companion_ids: [2] };
	const inf: FileOut = { ...file(2, 'INF'), kind: 'other' };
	return { ...lacking(['PES']), formats: ['EXP'], files: [exp, inf, ...others] };
}

describe('companion files', () => {
	it('leave the design together with their EXP', () => {
		const design = withCompanion();
		expect(isOnlyFile(design, design.files[0])).toBe(true);
		expect(isOnlyFile(design, design.files[1])).toBe(false);
	});

	it('do not hide that other files stay in the design', () => {
		const design = withCompanion(file(3, 'PES'));
		expect(isOnlyFile(design, design.files[0])).toBe(false);
	});

	it('get no chip and do not count as a second embroidery file', () => {
		const design = withCompanion();
		expect(isLoneFlagged(design)).toBe(true);
		expect(designChips(design, ['EXP', 'PES']).map(({ format }) => format)).toEqual(['EXP']);
	});
});

describe('designIssue', () => {
	afterEach(() => setLocale('en'));

	it('names one or several missing formats in German', () => {
		setLocale('de');

		expect(designIssue(lacking(['EXP']))).toBe('EXP fehlt');
		expect(designIssue(lacking(['EXP', 'VP3']))).toBe('EXP, VP3 fehlen');
	});

	it('names missing formats in English', () => {
		expect(designIssue(lacking(['EXP', 'VP3']))).toBe('EXP, VP3 missing');
	});
});
