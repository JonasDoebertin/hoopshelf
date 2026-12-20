import { PATTERN_LIST_DEPENDENCY } from '#lib/api/dependencies.js';
import type { PageLoad } from './$types';

export const load: PageLoad = ({ depends }) => {
	depends(PATTERN_LIST_DEPENDENCY);
};
