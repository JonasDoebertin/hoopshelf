import ArrowRightLeft from '@lucide/svelte/icons/arrow-right-left';
import Download from '@lucide/svelte/icons/download';
import ExternalLink from '@lucide/svelte/icons/external-link';
import FolderInput from '@lucide/svelte/icons/folder-input';
import LayoutGrid from '@lucide/svelte/icons/layout-grid';
import Pencil from '@lucide/svelte/icons/pencil';
import Trash2 from '@lucide/svelte/icons/trash-2';
import type { components } from '#lib/api/schema.js';
import type { ActionMenuItem } from '#lib/components/action-menu.js';
import { downloadedFileCount } from '#lib/components/companion-files.js';
import { isInstruction } from '#lib/components/instruction-files.js';
import { t } from '#lib/i18n/index.svelte.js';

type FileOut = components['schemas']['FileOut'];

type FileActionHandlers = {
	canMoveToDesign: boolean;
	inDesign: boolean;
	onmovetodesign: () => void;
	/** Moves it to the other files, or an instruction to the whole pattern. */
	onleavedesign: () => void;
	onrename: () => void;
	ondelete: () => void;
};

function downloadLabel(file: FileOut): string {
	if (file.archive_name === null) return t('editor.file.download');
	return t('editor.file.downloadArchive', { count: downloadedFileCount(file) });
}

function openAction(file: FileOut): ActionMenuItem[] {
	if (!isInstruction(file) || file.view_url === null) return [];
	return [{ label: t('editor.file.open'), icon: ExternalLink, href: file.view_url, newTab: true }];
}

function leaveDesignAction(file: FileOut, onselect: () => void): ActionMenuItem {
	return isInstruction(file)
		? { label: t('editor.file.moveToPattern'), icon: LayoutGrid, onselect }
		: { label: t('editor.file.moveToOther'), icon: FolderInput, onselect };
}

/** The ⋯ menu of a file that can move: embroidery files, instructions and other files. */
export function fileActions(
	file: FileOut,
	{
		canMoveToDesign,
		inDesign,
		onmovetodesign,
		onleavedesign,
		onrename,
		ondelete
	}: FileActionHandlers
): ActionMenuItem[] {
	return [
		...openAction(file),
		...(canMoveToDesign
			? [{ label: t('editor.file.moveToDesign'), icon: ArrowRightLeft, onselect: onmovetodesign }]
			: []),
		...(inDesign ? [leaveDesignAction(file, onleavedesign)] : []),
		...(file.can_rename
			? [{ label: t('editor.file.rename'), icon: Pencil, onselect: onrename }]
			: []),
		{ label: downloadLabel(file), icon: Download, href: file.download_url },
		{ label: t('editor.file.delete'), icon: Trash2, tone: 'danger', onselect: ondelete }
	];
}
