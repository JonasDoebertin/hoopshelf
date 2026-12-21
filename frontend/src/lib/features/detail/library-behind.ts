import type { AfterNavigate } from '$app/navigation';

type Arrival = {
	type: AfterNavigate['type'];
	shallow: boolean;
	fromLibrary: boolean;
};

/**
 * Whether this arrival created a history entry right after a library view. Entries reached by
 * back, forward or a reload keep what was recorded when they were created.
 */
export function arrivedFromLibrary({ type, shallow, fromLibrary }: Arrival): boolean {
	return !shallow && (type === 'link' || type === 'goto') && fromLibrary;
}
