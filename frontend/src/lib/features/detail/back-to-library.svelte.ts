import { page } from '$app/state';
import { libraryPathOf } from '#lib/features/library/search.svelte.js';
import { isPlainClick, markPageBehind } from './page-behind.svelte.js';

/**
 * The click handler of a pattern page's back link to the library: it returns to the library
 * view she opened the pattern from, with its search, filters and place in the list. Otherwise
 * the link opens the library. The history entry itself records whether a library view is
 * behind it, so back, forward and reloads keep the answer. Call it while a component initializes.
 */
export function backToLibrary(): (event: MouseEvent) => void {
	markPageBehind('libraryBehind', (url) => libraryPathOf(url.pathname) !== null);

	return (event) => {
		if (!page.state.libraryBehind || !isPlainClick(event)) return;
		event.preventDefault();
		history.back();
	};
}
