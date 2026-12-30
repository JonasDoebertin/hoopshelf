import { PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
import { listPatterns, type PatternPage } from '#lib/api/patterns.js';
import { type LibraryStatus, parseLibraryFilters, toListParams } from './libraryQuery.js';
import { librarySort } from './librarySort.svelte.js';

type LoadEvent = {
	url: URL;
	fetch: typeof globalThis.fetch;
	depends: (...dependencies: `${string}:${string}`[]) => void;
};

const withoutPatterns = () => null;
const withoutMatches = () => 0;

/**
 * Starts loading the first page of the library query in the URL, in the sort order she chose
 * last, without waiting for it. A search of the library also counts what it finds among the
 * patterns to review, as those are not in its list. `cancelFirstPage` aborts these requests once
 * a newer query replaces them.
 */
export function loadLibrary({ url, fetch, depends }: LoadEvent, status: LibraryStatus) {
	depends(PATTERN_LIST_DEPENDENCY);
	const listParams = toListParams(
		parseLibraryFilters(url.searchParams),
		status,
		librarySort.current
	);
	const requests = new AbortController();
	const { signal } = requests;
	const firstPage: Promise<PatternPage | null> = listPatterns(fetch, listParams, { signal }).catch(
		withoutPatterns
	);
	const reviewMatches: Promise<number> =
		status === 'saved' && listParams.q
			? listPatterns(fetch, { ...listParams, status: 'to_review', limit: 1 }, { signal })
					.then(({ total }) => total)
					.catch(withoutMatches)
			: Promise.resolve(0);
	return { listParams, firstPage, reviewMatches, cancelFirstPage: () => requests.abort() };
}
