import { invalidate } from '$app/navigation';
import { LIBRARY_SUMMARY_DEPENDENCY, PATTERN_LIST_DEPENDENCY } from './dependencies.js';

const KEEP_PAGE_STATE = true;

/**
 * Loads the library counts and list again. The page she is on keeps its `page.state`, so what
 * its history entry recorded (such as the page behind it) still holds afterwards.
 */
export function refreshLibrary(): Promise<unknown> {
	return Promise.all([
		invalidate(LIBRARY_SUMMARY_DEPENDENCY, KEEP_PAGE_STATE),
		invalidate(PATTERN_LIST_DEPENDENCY, KEEP_PAGE_STATE)
	]);
}
