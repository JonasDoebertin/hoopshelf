import ArrowRightLeft from '@lucide/svelte/icons/arrow-right-left';
import Download from '@lucide/svelte/icons/download';
import FolderInput from '@lucide/svelte/icons/folder-input';
import Trash2 from '@lucide/svelte/icons/trash-2';
import type { components } from '#lib/api/schema.js';
import type { ActionMenuItem } from '#lib/components/action-menu.js';
import { downloadedFileCount } from '#lib/components/companion-files.js';
import { t } from '#lib/i18n/index.svelte.js';

type FileOut = components['schemas']['FileOut'];

type FileActionHandlers = {
	canMoveToDesign: boolean;
	inDesign: boolean;
	onmovetodesign: () => void;
	onmovetoother: () => void;
	ondelete: () => void;
};

function downloadLabel(file: FileOut): string {
	if (file.archive_name === null) return t('editor.file.download');
	return t('editor.file.downloadArchive', { count: downloadedFileCount(file) });
}

/** The ⋯ menu of a file that can move: embroidery files and other files. */
export function fileActions(
	file: FileOut,
	{ canMoveToDesign, inDesign, onmovetodesign, onmovetoother, ondelete }: FileActionHandlers
): ActionMenuItem[] {
	return [
		...(canMoveToDesign
			? [{ label: t('editor.file.moveToDesign'), icon: ArrowRightLeft, onselect: onmovetodesign }]
			: []),
		...(inDesign
			? [{ label: t('editor.file.moveToOther'), icon: FolderInput, onselect: onmovetoother }]
			: []),
		{ label: downloadLabel(file), icon: Download, href: file.download_url },
		{ label: t('editor.file.delete'), icon: Trash2, tone: 'danger', onselect: ondelete }
	];
}
