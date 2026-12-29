import { afterEach, describe, expect, it } from 'vitest';
import type { components } from '#lib/api/schema.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { designIssue } from './design-status.js';

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

function file(id: number, format: string): FileOut {
	return {
		id,
		name: `Rose.${format.toLowerCase()}`,
		format,
		kind: 'embroidery',
		is_preferred: false,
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
		image_id: null,
		thumb_url: null,
		files: [file(1, 'PES'), file(2, 'JEF')]
	};
}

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
