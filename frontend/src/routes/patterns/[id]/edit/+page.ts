import { error, redirect } from '@sveltejs/kit';
import { resolve } from '$app/paths';
import { listCategories } from '#lib/api/editing.js';
import { getPatternDetail } from '#lib/api/patterns.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params, fetch }) => {
	const patternId = Number(params.id);
	if (!Number.isSafeInteger(patternId)) error(404, 'Not Found');
	const [pattern, categories] = await Promise.all([
		getPatternDetail(fetch, patternId),
		listCategories(fetch).catch(() => [])
	]);
	if (!pattern) error(404, 'Not Found');
	if (pattern.status === 'to_review') {
		redirect(307, resolve('/patterns/[id]/review', { id: params.id }));
	}
	return { pattern, categories };
};
