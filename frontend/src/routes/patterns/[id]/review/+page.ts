import { error } from '@sveltejs/kit';
import { PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
import { findPatternSummary } from '#lib/api/patterns.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params, fetch, depends }) => {
	depends(PATTERN_LIST_DEPENDENCY);
	const patternId = Number(params.id);
	const pattern = Number.isSafeInteger(patternId)
		? await findPatternSummary(fetch, patternId)
		: null;
	if (!pattern) error(404, 'Not Found');
	return { pattern };
};
