import { afterEach, expect, it } from 'vitest';
import { setLocale } from './index.svelte.js';

afterEach(() => {
	setLocale('en');
});

it('keeps the html lang attribute in step with the active language', () => {
	setLocale('de');
	expect(document.documentElement.lang).toBe('de');

	setLocale('en');
	expect(document.documentElement.lang).toBe('en');
});
