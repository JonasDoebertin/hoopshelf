import { untrack } from 'svelte';
import { goto } from '$app/navigation';
import { resolve } from '$app/paths';
import { page } from '$app/state';
import { DEFAULT_LIBRARY_QUERY, parseLibraryFilters, parseLibraryQuery } from './libraryQuery.js';
import { showLibrary } from './showLibrary.js';

export const SEARCH_DEBOUNCE_MS = 250;

/** The resolved path of the library route `pathname` points at, if it is one. */
export function libraryPathOf(pathname: string): string | null {
	return [resolve('/'), resolve('/to-review')].find((path) => path === pathname) ?? null;
}

/**
 * The text of the search fields. It follows the URL, and while she types it writes the URL:
 * the first change of a search adds a history entry, the later ones replace it.
 */
class LibrarySearch {
	text = $state('');
	focusRequested = $state(false);

	#typing: ReturnType<typeof setTimeout> | undefined;
	/** The search of a navigation that has not finished yet. */
	#pendingQ: string | null = null;

	input(text: string): void {
		this.text = text;
		clearTimeout(this.#typing);
		this.#typing = setTimeout(() => {
			this.#typing = undefined;
			void this.#show();
		}, SEARCH_DEBOUNCE_MS);
	}

	clear(): void {
		clearTimeout(this.#typing);
		this.#typing = undefined;
		this.text = '';
		void this.#show();
	}

	/** Takes the search of `url` unless she is typing. */
	follow(url: { pathname: string; searchParams: Pick<URLSearchParams, 'get' | 'getAll'> }): void {
		if (this.#typing !== undefined) return;
		const q = libraryPathOf(url.pathname) ? parseLibraryFilters(url.searchParams).q : '';
		if (q !== untrack(() => this.text).trim()) this.text = q;
	}

	/** Asks the search field of the library to take the focus, and opens the library for it. */
	requestFocus(): void {
		this.focusRequested = true;
		if (!libraryPathOf(page.url.pathname)) void goto(resolve('/'));
	}

	async #show(): Promise<void> {
		const q = this.text.trim();
		const libraryPath = libraryPathOf(page.url.pathname);
		const query = libraryPath ? parseLibraryQuery(page.url) : DEFAULT_LIBRARY_QUERY;
		const shownQ = this.#pendingQ ?? query.q;
		if (shownQ === q) return;
		const searchGoesOn = libraryPath !== null && shownQ !== '';
		this.#pendingQ = q;
		try {
			await showLibrary(libraryPath ?? resolve('/'), { ...query, q }, { replace: searchGoesOn });
		} finally {
			if (this.#pendingQ === q) this.#pendingQ = null;
		}
	}
}

export const librarySearch = new LibrarySearch();
