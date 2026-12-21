const NON_ALPHANUMERIC_RUNS = /[^\p{L}\p{N}]+/u;
const FALLBACK_ARCHIVE_TITLE = 'Pattern';

/** The name the server gives the archive of all files of one format (`download_file_name`). */
export function downloadFileName(title: string, format: string): string {
	const words = title.split(NON_ALPHANUMERIC_RUNS).filter(Boolean);
	return `${words.join('-') || FALLBACK_ARCHIVE_TITLE}_${format}.zip`;
}

export function formatDownloadHref(patternId: number, format: string): string {
	return `/api/patterns/${patternId}/download?format=${encodeURIComponent(format)}`;
}

export function originalZipHref(patternId: number): string {
	return `/api/patterns/${patternId}/original`;
}
