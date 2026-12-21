import { goto } from '$app/navigation';
import { page } from '$app/state';
import { type LibraryQuery, libraryHref, parseLibraryQuery } from './libraryQuery.js';

type ShowOptions = { replace?: boolean; state?: App.PageState };

/** The canonical address of what the library route shows now. */
export function currentLibraryHref(): string {
	return libraryHref(page.url.pathname, parseLibraryQuery(page.url));
}

/**
 * Shows `query` on the library route at the resolved `path`, keeping focus and scroll position.
 * Every change adds a history entry unless `replace` is set; showing what is already shown
 * adds none.
 */
export async function showLibrary(
	path: string,
	query: LibraryQuery,
	{ replace = false, state }: ShowOptions = {}
): Promise<void> {
	const href = libraryHref(path, query);
	if (href === currentLibraryHref()) return;
	// eslint-disable-next-line svelte/no-navigation-without-resolve -- callers pass a resolved path; only the query string is added
	await goto(href, { reset: false, replace, ...(state && { state }) });
}
