export function formatDownloadHref(patternId: number, format: string): string {
	return `/api/patterns/${patternId}/download?format=${encodeURIComponent(format)}`;
}

export function originalZipHref(patternId: number): string {
	return `/api/patterns/${patternId}/original`;
}
