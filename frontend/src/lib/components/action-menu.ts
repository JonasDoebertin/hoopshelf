import type { LucideIcon } from '@lucide/svelte';

type ActionMenuItemBase = {
	label: string;
	/** Set apart at the end of the row, such as a size. */
	detail?: string;
	icon?: LucideIcon;
	tone?: 'default' | 'danger';
	/** Set on every item of a menu that picks values: whether this value is picked. */
	checked?: boolean;
	/** Starts a named group of a sheet with this item. */
	groupHeading?: string;
	/** Draws a line above this item of a sheet. */
	separated?: boolean;
};

/** Fits the longest entry of a file's menu in every language, in pixels. */
export const FILE_MENU_WIDTH = 280;

/** An item runs `onselect`, or downloads `href` when it is a download link and then runs `onselect`. */
export type ActionMenuItem = ActionMenuItemBase &
	({ onselect: () => void; href?: never } | { href: string; onselect?: () => void });
