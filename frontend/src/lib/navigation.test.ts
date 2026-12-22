import { describe, expect, it } from 'vitest';
import { currentMark, isCurrentSection, patternPath, showsPattern } from './navigation';

describe('isCurrentSection', () => {
	it('treats the library as current on the start page and on saved patterns', () => {
		expect(isCurrentSection('/', '/')).toBe(true);
		expect(isCurrentSection('/', '/patterns/3')).toBe(true);
		expect(isCurrentSection('/', '/patterns/3/edit')).toBe(true);
		expect(isCurrentSection('/', '/settings')).toBe(false);
		expect(isCurrentSection('/', '/to-review')).toBe(false);
		expect(isCurrentSection('/', '/patterns/3/review')).toBe(false);
	});

	it('treats To review as current on its list and on the review of a pattern', () => {
		expect(isCurrentSection('/to-review', '/to-review')).toBe(true);
		expect(isCurrentSection('/to-review', '/patterns/3/review')).toBe(true);
		expect(isCurrentSection('/to-review', '/patterns/3')).toBe(false);
	});

	it('treats a section as current on its own page and its subpages', () => {
		expect(isCurrentSection('/settings', '/settings')).toBe(true);
		expect(isCurrentSection('/settings', '/settings/categories')).toBe(true);
	});

	it('does not match a section that merely shares a prefix', () => {
		expect(isCurrentSection('/upload', '/uploads')).toBe(false);
	});
});

describe('currentMark', () => {
	it('marks the link to the page she is on as the current page', () => {
		expect(currentMark('/', '/')).toBe('page');
		expect(currentMark('/settings', '/settings')).toBe('page');
	});

	it('marks the link of the section a page belongs to without calling it the page', () => {
		expect(currentMark('/', '/patterns/3')).toBe('true');
		expect(currentMark('/to-review', '/patterns/3/review')).toBe('true');
		expect(currentMark('/settings', '/settings/categories')).toBe('true');
	});

	it('leaves the other links unmarked', () => {
		expect(currentMark('/', '/settings')).toBeUndefined();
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

describe('showsPattern', () => {
	it('knows the pages of one pattern', () => {
		expect(showsPattern('/patterns/3', 3)).toBe(true);
		expect(showsPattern('/patterns/3/edit', 3)).toBe(true);
		expect(showsPattern('/patterns/3/review', 3)).toBe(true);
		expect(showsPattern('/patterns/33/review', 3)).toBe(false);
		expect(showsPattern('/to-review', 3)).toBe(false);
	});
});
