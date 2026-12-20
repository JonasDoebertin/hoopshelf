import { expect, test } from 'vitest';
import { catalogProblems, extendCatalogForTest, locales, setLocale, t } from './index.svelte.js';

test('translates and interpolates', () => {
	setLocale('en');
	expect(t('library.title')).toBe('Library');
	expect(t('pattern.designs', { count: 1 })).toBe('1 design');
	expect(t('pattern.designs', { count: 26 })).toBe('26 designs');
});

test('German is available and falls back to English for a missing key', () => {
	extendCatalogForTest({ 'test.only_in_english': 'Only in English' });
	setLocale('de');
	expect(t('library.title')).toBe('Bibliothek');
	expect(t('test.only_in_english')).toBe('Only in English');
});

test('an unknown key is returned as is', () => {
	expect(t('no.such.key')).toBe('no.such.key');
});

test('every catalog has the keys and placeholders of the English one', () => {
	expect(catalogProblems()).toEqual([]);
});

test('lists the catalogs by their own names', () => {
	expect(locales).toEqual([
		{ code: 'de', name: 'Deutsch' },
		{ code: 'en', name: 'English' }
	]);
});

test('ignores a locale without a catalog', () => {
	setLocale('en');
	setLocale('xx');
	expect(t('library.title')).toBe('Library');
});
