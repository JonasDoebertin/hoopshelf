import type { components } from '#lib/api/schema.js';
import { t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import { downloadFileName } from './download-name.js';

type DownloadOut = components['schemas']['DownloadOut'];

/** Her machine's format leads; without it, the first format the pattern has. */
export function splitDownloads(downloads: DownloadOut[]) {
	const preferred = downloads.find((entry) => entry.is_preferred);
	const primary = preferred ?? downloads[0];
	return { preferred, primary, others: downloads.filter((entry) => entry !== primary) };
}

export const downloadFileCount = (entry: DownloadOut) =>
	t('editor.fileCount', { count: entry.file_count });

/** The browser downloads the archive by itself; the toast names what arrives. */
export function announceDownload(title: string, entry: DownloadOut): void {
	toasts.show(
		t('detail.downloadToast', {
			name: downloadFileName(title, entry.format),
			files: downloadFileCount(entry)
		}),
		{ tone: 'download' }
	);
}
