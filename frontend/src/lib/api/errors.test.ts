import { afterEach, describe, expect, it } from 'vitest';
import { extendCatalogForTest, setLocale } from '#lib/i18n/index.svelte.js';
import { errorMessage } from './errors.js';

describe('errorMessage', () => {
	afterEach(() => {
		setLocale('en');
	});

	it('translates a known error code', () => {
		expect(errorMessage({ error: { code: 'not_found', params: {} } })).toBe(
			'We could not find what you were looking for.'
		);
	});

	it('uses the active language', () => {
		setLocale('de');

		expect(errorMessage({ error: { code: 'not_found', params: {} } })).toBe(
			'Wir konnten nicht finden, wonach du suchst.'
		);
	});

	it('fills in scalar params and ignores structured ones', () => {
		extendCatalogForTest({ 'error.name_taken_for_test': 'Category {name} already exists' });

		expect(
			errorMessage({
				error: { code: 'name_taken_for_test', params: { name: 'Animals', fields: [] } }
			})
		).toBe('Category Animals already exists');
	});

	it.each([
		['en', 1, 'Too many attempts. Try again in 1 second.'],
		['en', 30, 'Too many attempts. Try again in 30 seconds.'],
		['en', 60, 'Too many attempts. Try again in 1 minute.'],
		['de', 30, 'Zu viele Versuche. Versuch es in 30 Sekunden noch einmal.'],
		['de', 90, 'Zu viele Versuche. Versuch es in 2 Minuten noch einmal.']
	])('says in %s how long %i seconds of waiting are', (language, seconds, text) => {
		setLocale(language);

		expect(
			errorMessage({
				error: { code: 'too_many_attempts', params: { retry_after_seconds: seconds } }
			})
		).toBe(text);
	});

	it('falls back to the generic message for an unknown code', () => {
		expect(errorMessage({ error: { code: 'never_heard_of_it', params: {} } })).toBe(
			'Something went wrong. Please try again.'
		);
	});

	it('falls back to the generic message when the response had no error body', () => {
		expect(errorMessage(undefined)).toBe('Something went wrong. Please try again.');
	});
});
