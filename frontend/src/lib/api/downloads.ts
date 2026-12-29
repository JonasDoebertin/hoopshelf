export function formatDownloadHref(patternId: number, format: string): string {
	return `/api/patterns/${patternId}/download?format=${encodeURIComponent(format)}`;
}
