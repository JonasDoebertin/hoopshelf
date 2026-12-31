import { describe, expect, it } from 'vitest';
import { matchesFilter, tagKey } from './names.js';

describe('tagKey', () => {
	it.each([
		['Herbst', 'herbst'],
		['  winter   holidays ', 'Winter Holidays'],
		['A\u0308rmel', 'ärmel'],
		['Straße', 'STRASSE']
	])('takes %j and %j for the same tag', (left, right) => {
		expect(tagKey(left)).toBe(tagKey(right));
	});

	it('keeps umlauts apart, as the server does', () => {
		expect(tagKey('Bär')).not.toBe(tagKey('Bar'));
	});
});

describe('matchesFilter', () => {
	it.each([
		['christmas', 'MAS'],
		['Ärmel', 'arm'],
		['Straße', 'strass'],
		['baby', ' baby ']
	])('finds %j with %j', (name, filter) => {
		expect(matchesFilter(name, filter)).toBe(true);
	});

	it('leaves out other names', () => {
		expect(matchesFilter('christmas', 'xmas')).toBe(false);
	});
});
