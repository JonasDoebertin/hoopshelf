import type { AfterNavigate } from '$app/navigation';

type Arrival = {
	type: AfterNavigate['type'];
	/** For back and forward: how many history entries she moved. */
	delta?: number;
	fromLibrary: boolean;
};

/**
 * Whether the history entry before this page is a library view. Coming back to the page,
 * the entry before it is the one it was the last time, which `remembered` holds.
 */
export function libraryIsBehind(arrival: Arrival, remembered: boolean | undefined): boolean {
	if (arrival.type === 'popstate' && (arrival.delta ?? 0) < 0) return remembered ?? false;
	return arrival.fromLibrary;
}
