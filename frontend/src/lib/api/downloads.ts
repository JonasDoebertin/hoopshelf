import { api } from './client.js';
import { dataOrFailure } from './failure.js';

export function formatDownloadHref(patternId: number, format: string): string {
	return `/api/patterns/${patternId}/download?format=${encodeURIComponent(format)}`;
}

/** The archive of all files of one format, built by the server on request. */
export function fetchFormatArchive(patternId: number, format: string): Promise<Blob> {
	return dataOrFailure<Blob>(
		api.GET('/api/patterns/{pattern_id}/download', {
			params: { path: { pattern_id: patternId }, query: { format } },
			parseAs: 'blob'
		})
	);
}

export function originalZipHref(patternId: number): string {
	return `/api/patterns/${patternId}/original`;
}
