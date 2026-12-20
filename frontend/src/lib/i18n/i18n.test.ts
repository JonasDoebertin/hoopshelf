import { expect, test } from 'vitest';
import {
	catalogProblems,
	findCatalogProblems,
	extendCatalogForTest,
	locales,
	setLocale,
	t
} from './index.svelte.js';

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

const validEnglish = {
	$name: 'English',
	$intl: 'en-GB',
	'a.count': { one: '{count} a', other: '{count} as' },
	'a.plain': 'Plain'
};

test('accepts a complete test catalog', () => {
	expect(findCatalogProblems({ en: validEnglish })).toEqual([]);
});

test('flags missing metadata in any catalog, English included', () => {
	const problems = findCatalogProblems({
		en: { 'a.plain': 'Plain' },
		de: { $name: 'Deutsch', 'a.plain': 'Schlicht' }
	});
	expect(problems).toContain('en: missing $name');
	expect(problems).toContain('en: missing $intl');
	expect(problems).toContain('de: missing $intl');
});

test('flags a plural entry without the other form', () => {
	const problems = findCatalogProblems({
		en: { ...validEnglish, 'a.count': { one: '{count} a' } }
	});
	expect(problems).toEqual(['en: a.count is missing plural form other']);
});

test('flags a plural reference translated as a plain string and the reverse', () => {
	const problems = findCatalogProblems({
		en: validEnglish,
		de: {
			$name: 'Deutsch',
			$intl: 'de-DE',
			'a.count': '{count} As',
			'a.plain': { one: 'Schlicht', other: 'Schlicht' }
		}
	});
	expect(problems).toEqual([
		'de: a.count must be a plural entry',
		'de: a.plain must be a plain string'
	]);
});
