const NON_ALPHANUMERIC_RUNS = /[^\p{L}\p{N}]+/u;
const FALLBACK_ARCHIVE_TITLE = 'Pattern';

/** The name the server gives the archive of all files of one format (`download_file_name`). */
export function downloadFileName(title: string, format: string): string {
	const words = title.normalize('NFC').split(NON_ALPHANUMERIC_RUNS).filter(Boolean);
	return `${words.join('-') || FALLBACK_ARCHIVE_TITLE}_${format}.zip`;
}
