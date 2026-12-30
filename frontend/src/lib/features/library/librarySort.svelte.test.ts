import { beforeEach, describe, expect, it } from 'vitest';
import { LIBRARY_SORT_STORAGE_KEY, LibrarySortChoice } from './librarySort.svelte.js';

describe('the sort order of the library', () => {
	beforeEach(() => localStorage.removeItem(LIBRARY_SORT_STORAGE_KEY));

	it('starts with the newest patterns', () => {
		expect(new LibrarySortChoice().current).toBe('newest');
	});

	it('is the last chosen one when the app is opened again', () => {
		new LibrarySortChoice().choose('title_asc');

		expect(new LibrarySortChoice().current).toBe('title_asc');
	});

	it('ignores a stored value it does not know', () => {
		localStorage.setItem(LIBRARY_SORT_STORAGE_KEY, 'random');

		expect(new LibrarySortChoice().current).toBe('newest');
	});
});
