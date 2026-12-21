import { afterNavigate } from '$app/navigation';
import { libraryPathOf } from '#lib/features/library/search.svelte.js';
import { libraryIsBehind } from './library-behind.js';

// No view reads it: it only carries what a pattern page learned to its next visit.
// eslint-disable-next-line svelte/prefer-svelte-reactivity
const libraryBehindPattern = new Map<number, boolean>();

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
 * the link opens the library. Call it while a component initializes.
 */
export function backToLibrary(patternId: () => number): (event: MouseEvent) => void {
	let behind = false;

	afterNavigate((navigation) => {
		if (navigation.shallow) return;
		const id = patternId();
		behind = libraryIsBehind(
			{
				type: navigation.type,
				delta: navigation.type === 'popstate' ? navigation.delta : undefined,
				fromLibrary: libraryPathOf(navigation.from?.url.pathname ?? '') !== null
			},
			libraryBehindPattern.get(id)
		);
		libraryBehindPattern.set(id, behind);
	});

	return (event) => {
		if (!behind || !isPlainClick(event)) return;
		event.preventDefault();
		history.back();
	};
}
