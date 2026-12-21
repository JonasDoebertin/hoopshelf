import { PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
import { listPatterns, type PatternPage } from '#lib/api/patterns.js';
import { type LibraryFilters, parseLibraryFilters, toListParams } from './libraryQuery.js';

type LoadEvent = {
	url: URL;
	fetch: typeof globalThis.fetch;
	depends: (...dependencies: `${string}:${string}`[]) => void;
};

const withoutPatterns = () => null;

/** Starts loading the first page of the library query in the URL, without waiting for it. */
export function loadLibrary(
	{ url, fetch, depends }: LoadEvent,
	fixed: Partial<LibraryFilters> = {}
) {
	depends(PATTERN_LIST_DEPENDENCY);
	const listParams = toListParams({ ...parseLibraryFilters(url.searchParams), ...fixed });
	const firstPage: Promise<PatternPage | null> = listPatterns(fetch, listParams).catch(
		withoutPatterns
	);
	return { listParams, firstPage };
}
