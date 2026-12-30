import { describe, expect, it } from 'vitest';
import { fittingTagCount } from './fitting-tags.js';

const line = { moreWidth: 30, gap: 6 };

describe('fittingTagCount', () => {
	it('shows every tag when they fit exactly', () => {
		expect(fittingTagCount({ ...line, widths: [50, 50, 50], available: 162 })).toBe(3);
	});

	it('leaves room for the number of tags left out', () => {
		expect(fittingTagCount({ ...line, widths: [50, 50, 50], available: 161 })).toBe(2);
		expect(fittingTagCount({ ...line, widths: [50, 50, 50], available: 141 })).toBe(1);
	});

	it('always shows one tag, however long it is', () => {
		expect(fittingTagCount({ ...line, widths: [500, 50], available: 100 })).toBe(1);
		expect(fittingTagCount({ ...line, widths: [500], available: 100 })).toBe(1);
	});

	it('has nothing to show without tags', () => {
		expect(fittingTagCount({ ...line, widths: [], available: 100 })).toBe(0);
	});
});
