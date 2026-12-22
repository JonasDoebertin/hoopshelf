import { expect, test, vi } from 'vitest';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { formatBytes, formatDate, formatDimensions, formatList, formatNumber } from './format';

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

test('joins a list the way the active language does', () => {
	setLocale('en');
	expect(formatList(['10 x 10 cm', '13 x 18 cm'])).toBe('10 x 10 cm and 13 x 18 cm');
	setLocale('de');
	expect(formatList(['10 x 10 cm', '13 x 18 cm'])).toBe('10 x 10 cm und 13 x 18 cm');
});

test('builds each formatter once per language', () => {
	const NumberFormat = vi.spyOn(Intl, 'NumberFormat');

	setLocale('en');
	for (let value = 0; value < 100; value += 1) formatNumber(value, 3);
	setLocale('de');
	formatNumber(1, 3);
	formatNumber(2, 3);

	expect(NumberFormat).toHaveBeenCalledTimes(2);
	NumberFormat.mockRestore();
});
