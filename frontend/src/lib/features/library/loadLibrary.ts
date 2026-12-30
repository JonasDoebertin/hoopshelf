import { PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
import { listPatterns, type PatternPage } from '#lib/api/patterns.js';
import { type LibraryFilters, parseLibraryFilters, toListParams } from './libraryQuery.js';
import { librarySort } from './librarySort.svelte.js';

type LoadEvent = {
	url: URL;
	fetch: typeof globalThis.fetch;
	depends: (...dependencies: `${string}:${string}`[]) => void;
};

const withoutPatterns = () => null;

/**
 * Starts loading the first page of the library query in the URL, in the sort order she chose
 * last, without waiting for it.
 * `cancelFirstPage` aborts that request once a newer query replaces it.
 */
export function loadLibrary(
	{ url, fetch, depends }: LoadEvent,
	fixed: Partial<LibraryFilters> = {}
) {
	depends(PATTERN_LIST_DEPENDENCY);
	const listParams = toListParams(
		{ ...parseLibraryFilters(url.searchParams), ...fixed },
		librarySort.current
	);
	const request = new AbortController();
	const firstPage: Promise<PatternPage | null> = listPatterns(fetch, listParams, {
		signal: request.signal
	}).catch(withoutPatterns);
	return { listParams, firstPage, cancelFirstPage: () => request.abort() };
}
