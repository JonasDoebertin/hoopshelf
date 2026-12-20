import { expect, test } from 'vitest';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { formatBytes, formatDate, formatDimensions, formatNumber } from './format';

test('formats the way the design shows', () => {
	setLocale('en');
	expect(formatBytes(7130316)).toBe('6.8 MB');
	expect(formatBytes(43008)).toBe('42 KB');
	expect(formatNumber(12431)).toBe('12,431');
	expect(formatDimensions(100, 96)).toBe('10.0 x 9.6 cm');
	expect(formatDate('2026-12-18T10:00:00Z')).toBe('18 Dec 2026');
});

test('follows the number conventions of the active language', () => {
	setLocale('de');
	expect(formatNumber(12431)).toBe('12.431');
	expect(formatBytes(7130316)).toBe('6,8 MB');
	expect(formatDimensions(100, 96)).toBe('10,0 x 9,6 cm');
});
