import type { AfterNavigate } from '$app/navigation';

type Arrival = {
	type: AfterNavigate['type'];
	shallow: boolean;
	/** She came from the page in question. */
	fromThatPage: boolean;
};

/**
 * Whether this arrival created a history entry right after that page. Entries reached by back,
 * forward or a reload keep what was recorded when they were created.
 */
export function arrivedFrom({ type, shallow, fromThatPage }: Arrival): boolean {
	return !shallow && (type === 'link' || type === 'goto') && fromThatPage;
}
