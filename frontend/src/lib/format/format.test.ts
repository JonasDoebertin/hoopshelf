import { expect, test, vi } from 'vitest';
import { setLocale } from '#lib/i18n/index.svelte.js';
import {
	formatBytes,
	formatBytesWithin,
	formatDate,
	formatDimensions,
	formatList,
	formatNumber,
	formatTimeAgo
} from './format';

test('formats the way the design shows', () => {
	setLocale('en');
	expect(formatBytes(7130316)).toBe('6.8 MB');
	expect(formatBytes(43008)).toBe('42 KB');
	expect(formatNumber(12431)).toBe('12,431');
	expect(formatDimensions(100, 96)).toBe('10.0 x 9.6 cm');
	expect(formatDate('2026-12-18T10:00:00Z')).toBe('18 Dec 2026');
});

test('gives a part of a size in the unit of the whole', () => {
	setLocale('en');
	expect(formatBytesWithin(512 * 1024, 7130316)).toBe('0.5');
	expect(formatBytesWithin(3250586, 7130316)).toBe('3.1');
	expect(formatBytesWithin(0, 0)).toBe('0');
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

test('says how long ago something happened in the active language', () => {
	const now = Date.parse('2026-12-23T12:00:00Z');
	setLocale('en');
	expect(formatTimeAgo('2026-12-23T11:59:40Z', now)).toBe('now');
	expect(formatTimeAgo('2026-12-23T11:55:00Z', now)).toBe('5 minutes ago');
	expect(formatTimeAgo('2026-12-23T10:00:00Z', now)).toBe('2 hours ago');
	expect(formatTimeAgo('2026-12-21T12:00:00Z', now)).toBe('2 days ago');
	setLocale('de');
	expect(formatTimeAgo('2026-12-23T10:00:00Z', now)).toBe('vor 2 Stunden');
});
