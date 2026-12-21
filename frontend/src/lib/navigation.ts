export function isCurrentSection(sectionPath: string, pathname: string): boolean {
	if (sectionPath === '/') return pathname === '/';
	return pathname === sectionPath || pathname.startsWith(`${sectionPath}/`);
}

export function patternReviewPath(patternId: number): string {
	return `/patterns/${patternId}/review`;
}

export function patternPath(pattern: { id: number; status: 'to_review' | 'saved' }): string {
	return pattern.status === 'to_review' ? patternReviewPath(pattern.id) : `/patterns/${pattern.id}`;
}
