import { PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
import { listPatterns } from '#lib/api/patterns.js';
import type { PageLoad } from './$types';

const withoutPatterns = () => null;

export const load: PageLoad = ({ fetch, depends }) => {
	depends(PATTERN_LIST_DEPENDENCY);
	return { firstPage: listPatterns(fetch).catch(withoutPatterns) };
};
