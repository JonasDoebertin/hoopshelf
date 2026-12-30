import { DEFAULT_LIBRARY_SORT, LIBRARY_SORTS, type LibrarySort } from './libraryQuery.js';

export const LIBRARY_SORT_STORAGE_KEY = 'hoopshelf.library.sort';

function storedSort(): LibrarySort {
	try {
		const stored = localStorage.getItem(LIBRARY_SORT_STORAGE_KEY);
		return LIBRARY_SORTS.find((sort) => sort === stored) ?? DEFAULT_LIBRARY_SORT;
	} catch {
		return DEFAULT_LIBRARY_SORT;
	}
}

/**
 * The sort order she chose last. It is hers rather than part of a view, so it is kept in the
 * browser and not in the URL, where every plain link to the library would lose it.
 */
export class LibrarySortChoice {
	#current = $state(storedSort());

	get current(): LibrarySort {
		return this.#current;
	}

	choose(sort: LibrarySort): void {
		this.#current = sort;
		try {
			localStorage.setItem(LIBRARY_SORT_STORAGE_KEY, sort);
		} catch {
			// Without storage the choice lasts until the app is loaded again.
		}
	}
}

export const librarySort = new LibrarySortChoice();
