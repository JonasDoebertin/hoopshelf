import { goto } from '$app/navigation';
import { type LibraryQuery, libraryHref } from './libraryQuery.js';

/**
 * Shows `query` on the library route at the resolved `path`, keeping focus and scroll position.
 * Every change adds a history entry unless `replace` is set.
 */
export function showLibrary(
	path: string,
	query: LibraryQuery,
	{ replace = false }: { replace?: boolean } = {}
): Promise<void> {
	// eslint-disable-next-line svelte/no-navigation-without-resolve -- callers pass a resolved path; only the query string is added
	return goto(libraryHref(path, query), { reset: false, replace });
}
