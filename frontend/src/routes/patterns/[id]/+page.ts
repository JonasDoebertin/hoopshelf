import { error, redirect } from '@sveltejs/kit';
import { resolve } from '$app/paths';
import { getPatternDetail } from '#lib/api/patterns.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params, fetch }) => {
	const patternId = Number(params.id);
	const pattern = Number.isSafeInteger(patternId) ? await getPatternDetail(fetch, patternId) : null;
	if (!pattern) error(404, 'Not Found');
	if (pattern.status === 'to_review') {
		redirect(307, resolve('/patterns/[id]/review', { id: params.id }));
	}
	return { pattern };
};
