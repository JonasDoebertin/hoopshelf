import { describe, expect, it } from 'vitest';
import { isCurrentSection, patternPath } from './navigation';

describe('isCurrentSection', () => {
	it('treats the library as current only on the start page', () => {
		expect(isCurrentSection('/', '/')).toBe(true);
		expect(isCurrentSection('/', '/settings')).toBe(false);
	});

	it('treats a section as current on its own page and its subpages', () => {
		expect(isCurrentSection('/settings', '/settings')).toBe(true);
		expect(isCurrentSection('/settings', '/settings/categories')).toBe(true);
	});

	it('does not match a section that merely shares a prefix', () => {
		expect(isCurrentSection('/upload', '/uploads')).toBe(false);
	});
});

describe('patternPath', () => {
	it('leads to the review while a pattern waits for it', () => {
		expect(patternPath({ id: 3, status: 'to_review' })).toBe('/patterns/3/review');
	});

	it('leads to the detail page of a saved pattern', () => {
		expect(patternPath({ id: 3, status: 'saved' })).toBe('/patterns/3');
	});
});
