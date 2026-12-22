import { fetchFormatArchive } from '#lib/api/downloads.js';
import { errorMessage } from '#lib/api/errors.js';
import { ApiFailure, isSignInRequired } from '#lib/api/failure.js';
import type { components } from '#lib/api/schema.js';
import { t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import { downloadFileName } from './download-name.js';
import { isPlainClick } from './page-behind.svelte.js';
import { saveFile } from './save-file.js';

type DownloadOut = components['schemas']['DownloadOut'];

/** Her machine's format leads; without it, the first format the pattern has. */
export function splitDownloads(downloads: DownloadOut[]) {
	const preferred = downloads.find((entry) => entry.is_preferred);
	const primary = preferred ?? downloads[0];
	return { preferred, primary, others: downloads.filter((entry) => entry !== primary) };
}

export const downloadFileCount = (entry: DownloadOut) =>
	t('editor.fileCount', { count: entry.file_count });

function failureMessage(failure: unknown): string {
	const body = failure instanceof ApiFailure ? failure.body : undefined;
	return body ? errorMessage(body) : t('loadFailed.text');
}

/**
 * Fetches the archive before the browser saves it, so the toast names the archive only once it
 * has arrived, and says what went wrong otherwise. A click that opens the link in a new tab or
 * window stays with the browser.
 */
export async function downloadArchive(
	event: MouseEvent,
	patternId: number,
	title: string,
	entry: DownloadOut
): Promise<void> {
	if (!isPlainClick(event)) return;
	event.preventDefault();
	let archive: Blob;
	try {
		archive = await fetchFormatArchive(patternId, entry.format);
	} catch (failure) {
		if (!isSignInRequired(failure)) toasts.show(failureMessage(failure), { tone: 'danger' });
		return;
	}
	const name = downloadFileName(title, entry.format);
	saveFile(archive, name);
	toasts.show(t('detail.downloadToast', { name, files: downloadFileCount(entry) }));
}
