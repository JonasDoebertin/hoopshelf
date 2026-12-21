import { goto, invalidate } from '$app/navigation';
import { resolve } from '$app/paths';
import { LIBRARY_SUMMARY_DEPENDENCY, PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
import { ApiFailure, deletePattern } from '#lib/api/editing.js';
import { errorMessage } from '#lib/api/errors.js';
import { t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import { upload } from '#lib/stores/upload.svelte.js';

const NOT_FOUND = 404;

/**
 * Deletes a saved pattern and opens the library. A pattern deleted elsewhere counts as gone.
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
	await Promise.all([
		invalidate(LIBRARY_SUMMARY_DEPENDENCY),
		invalidate(PATTERN_LIST_DEPENDENCY)
	]).catch(() => undefined);
	await goto(resolve('/'));
	return true;
}
