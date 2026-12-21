import { afterNavigate, goto, invalidate } from '$app/navigation';
import { page } from '$app/state';
import { arrivedFrom } from './entry-behind.js';

type PageBehind = 'libraryBehind' | 'patternBehind';

const KEEP_PAGE_STATE = true;

/** A click that follows a link in place, not one that opens it in a new tab or window. */
export function isPlainClick(event: MouseEvent): boolean {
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
 * Records on the history entry she arrives on that the page she came from is behind it, when
 * `isThatPage` says it is the page in question. The mark survives back, forward and reloads.
 * Call it while a component initializes.
 */
export function markPageBehind(mark: PageBehind, isThatPage: (url: URL) => boolean): void {
	afterNavigate(({ type, shallow, from }) => {
		const fromThatPage = from !== null && isThatPage(from.url);
		if (!arrivedFrom({ type, shallow, fromThatPage })) return;
		// eslint-disable-next-line svelte/no-navigation-without-resolve -- stays on the resolved page it is on
		void goto(page.url.href, {
			shallow: true,
			replace: true,
			persistState: true,
			state: { ...page.state, [mark]: true }
		});
	});
}

type Leaving = {
	/** The entry behind this one is the page at `href`. */
	pageBehind?: boolean;
	/** Load dependencies to run again, so the page she lands on shows what changed. */
	refresh?: string[];
};

/**
 * Leaves this page for the page at `href` without keeping this page's entry in front of it:
 * back, when that page is the entry behind, so it keeps its place; otherwise to `href` in place
 * of this entry.
 */
export async function leavePage(
	href: string,
	{ pageBehind = false, refresh = [] }: Leaving = {}
): Promise<void> {
	if (pageBehind) {
		await Promise.all(refresh.map((dependency) => invalidate(dependency, KEEP_PAGE_STATE))).catch(
			() => undefined
		);
		history.back();
		return;
	}
	// eslint-disable-next-line svelte/no-navigation-without-resolve -- callers pass resolved paths
	await goto(href, { replace: true, invalidate: refresh });
}
