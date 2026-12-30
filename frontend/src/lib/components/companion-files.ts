import type { components } from '#lib/api/schema.js';
import { t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';

type FileOut = components['schemas']['FileOut'];

/** Where a companion stands below its EXP; the line that joins them ends at the last one. */
export type CompanionPosition = 'middle' | 'last';

export function companionPositions(files: FileOut[]): Map<number, CompanionPosition> {
	return new Map(
		files.flatMap(({ companion_ids: ids }) =>
			ids.map((id, index) => [id, index === ids.length - 1 ? 'last' : 'middle'] as const)
		)
	);
}

export const downloadedFileCount = (file: FileOut) => 1 + file.companion_ids.length;

/** An EXP with companions arrives as a ZIP, so the toast names what the link does not say. */
export function announceCompanionArchive(file: FileOut): void {
	if (file.archive_name === null) return;
	toasts.show(
		t('detail.downloadToast', {
			name: file.archive_name,
			files: t('editor.fileCount', { count: downloadedFileCount(file) })
		}),
		{ tone: 'download' }
	);
}
