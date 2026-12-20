export function isCurrentSection(sectionPath: string, pathname: string): boolean {
	if (sectionPath === '/') return pathname === '/';
	return pathname === sectionPath || pathname.startsWith(`${sectionPath}/`);
}
