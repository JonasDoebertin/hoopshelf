import Download from '@lucide/svelte/icons/download';
import EyeOff from '@lucide/svelte/icons/eye-off';
import ImageIcon from '@lucide/svelte/icons/image';
import Trash2 from '@lucide/svelte/icons/trash-2';
import type { components } from '#lib/api/schema.js';
import type { ActionMenuItem } from '#lib/components/action-menu.js';
import { t } from '#lib/i18n/index.svelte.js';

export type PhotoFile = components['schemas']['PhotoFileOut'];

/** The formats the server takes as photos; naming no HEIC makes an iPhone convert its photos. */
export const PHOTO_ACCEPT = 'image/jpeg,image/png,image/webp,image/gif,image/bmp';

type PhotoActionHandlers = {
	isCover: boolean;
	onsetcover: () => void;
	onhide: () => void;
	ondelete: () => void;
};

/** A photo from the ZIP can be hidden, one someone added can be deleted. */
export function photoActions(
	file: PhotoFile,
	{ isCover, onsetcover, onhide, ondelete }: PhotoActionHandlers
): ActionMenuItem[] {
	return [
		...(isCover
			? []
			: [{ label: t('galleryThumb.setCover'), icon: ImageIcon, onselect: onsetcover }]),
		{ label: t('editor.photo.download'), icon: Download, href: file.download_url },
		file.is_added
			? { label: t('editor.photo.delete'), icon: Trash2, tone: 'danger', onselect: ondelete }
			: { label: t('editor.photo.hide'), icon: EyeOff, onselect: onhide }
	];
}
