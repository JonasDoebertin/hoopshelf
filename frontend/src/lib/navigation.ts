const SAVED_PATTERN_PAGE = /^\/patterns\/\d+(\/edit)?$/;
const REVIEW_PAGE = /^\/patterns\/\d+\/review$/;

/** A saved pattern belongs to the library, a pattern in review to "To review". */
export function isCurrentSection(sectionPath: string, pathname: string): boolean {
	if (sectionPath === '/') return pathname === '/' || SAVED_PATTERN_PAGE.test(pathname);
	if (sectionPath === '/to-review' && REVIEW_PAGE.test(pathname)) return true;
	return pathname === sectionPath || pathname.startsWith(`${sectionPath}/`);
}

/**
 * How a navigation link marks itself: `page` on the page it leads to, `true` on a page
 * that belongs to its section, such as a pattern under the library.
 */
export function currentMark(sectionPath: string, pathname: string): 'page' | 'true' | undefined {
	if (pathname === sectionPath) return 'page';
	return isCurrentSection(sectionPath, pathname) ? 'true' : undefined;
}

export function patternReviewPath(patternId: number): string {
	return `/patterns/${patternId}/review`;
}

export function patternPath(pattern: { id: number; status: 'to_review' | 'saved' }): string {
	return pattern.status === 'to_review' ? patternReviewPath(pattern.id) : `/patterns/${pattern.id}`;
}

export function showsPattern(pathname: string, patternId: number): boolean {
	return [
		`/patterns/${patternId}`,
		`/patterns/${patternId}/edit`,
		patternReviewPath(patternId)
	].includes(pathname);
}
