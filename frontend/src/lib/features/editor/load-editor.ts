import { error, redirect } from '@sveltejs/kit';
import { resolve } from '$app/paths';
import { listCategories } from '#lib/api/editing.js';
import { getPatternDetail } from '#lib/api/patterns.js';
import { getSettings } from '#lib/api/settings.js';
import type { EditorMode } from './editor-mode.js';

type LoadEvent = {
	params: { id: string };
	fetch: typeof globalThis.fetch;
};

/**
 * Loads a pattern, the categories and whether AI suggestions are on for the editor. A pattern the mode does not fit opens its
 * own page: one to review its review page, a saved one its pattern page.
 */
export async function loadEditor({ params, fetch }: LoadEvent, mode: EditorMode) {
	const patternId = Number(params.id);
	if (!Number.isSafeInteger(patternId)) error(404, 'Not Found');
	const [pattern, categories, aiEnabled] = await Promise.all([
		getPatternDetail(fetch, patternId),
		listCategories(fetch).catch(() => []),
		getSettings(fetch)
			.then((settings) => settings.ai.enabled)
			.catch(() => false)
	]);
	if (!pattern) error(404, 'Not Found');
	if (mode === 'edit' && pattern.status === 'to_review') {
		redirect(307, resolve('/patterns/[id]/review', { id: params.id }));
	}
	if (mode === 'review' && pattern.status === 'saved') {
		redirect(307, resolve('/patterns/[id]', { id: params.id }));
	}
	return { pattern, categories, aiEnabled };
}
