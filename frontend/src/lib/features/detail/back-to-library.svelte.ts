import { afterNavigate, goto } from '$app/navigation';
import { page } from '$app/state';
import { libraryPathOf } from '#lib/features/library/search.svelte.js';
import { arrivedFromLibrary } from './library-behind.js';

function isPlainClick(event: MouseEvent): boolean {
	return (
		!event.defaultPrevented &&
		event.button === 0 &&
		!event.metaKey &&
		!event.ctrlKey &&
		!event.shiftKey &&
		!event.altKey
	);
}

/**
 * The click handler of a pattern page's back link to the library: it returns to the library
 * view she opened the pattern from, with its search, filters and place in the list. Otherwise
 * the link opens the library. The history entry itself records whether a library view is
 * behind it, so back, forward and reloads keep the answer. Call it while a component initializes.
 */
export function backToLibrary(): (event: MouseEvent) => void {
	afterNavigate((navigation) => {
		const fromLibrary = libraryPathOf(navigation.from?.url.pathname ?? '') !== null;
		if (!arrivedFromLibrary({ type: navigation.type, shallow: navigation.shallow, fromLibrary })) {
			return;
		}
		// eslint-disable-next-line svelte/no-navigation-without-resolve -- stays on the resolved page it is on
		void goto(page.url.href, {
			shallow: true,
			replace: true,
			persistState: true,
			state: { ...page.state, libraryBehind: true }
		});
	});

	return (event) => {
		if (!page.state.libraryBehind || !isPlainClick(event)) return;
		event.preventDefault();
		history.back();
	};
}
