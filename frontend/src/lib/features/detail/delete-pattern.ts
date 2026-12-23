import { resolve } from '$app/paths';
import { page } from '$app/state';
import { LIBRARY_SUMMARY_DEPENDENCY, PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
import { deletePattern } from '#lib/api/editing.js';
import { ApiFailure } from '#lib/api/failure.js';
import { errorMessage } from '#lib/api/errors.js';
import { t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import { upload } from '#lib/stores/upload.svelte.js';
import { leavePage } from './page-behind.svelte.js';

const NOT_FOUND = 404;

/**
 * Deletes a saved pattern and returns to the library view behind it, or opens the library. The
 * pattern's page does not stay in the history. A pattern deleted elsewhere counts as gone.
 * Answers false, after a toast, when the pattern is still there.
 */
export async function deletePatternAndLeave(patternId: number): Promise<boolean> {
	try {
		await deletePattern(patternId);
	} catch (error) {
		const alreadyGone = error instanceof ApiFailure && error.status === NOT_FOUND;
		if (!alreadyGone) {
			const text = error instanceof ApiFailure ? errorMessage(error.body) : t('error.unknown');
			toasts.show(text, { tone: 'danger' });
			return false;
		}
	}
	upload.forgetPattern(patternId);
	await leavePage(resolve('/'), {
		pageBehind: page.state.libraryBehind,
		refresh: [LIBRARY_SUMMARY_DEPENDENCY, PATTERN_LIST_DEPENDENCY]
	});
	return true;
}
