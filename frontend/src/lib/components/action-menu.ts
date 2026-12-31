import type { LucideIcon } from '@lucide/svelte';

type ActionMenuItemBase = {
	label: string;
	/** Set apart at the end of the row, such as a size. */
	detail?: string;
	icon?: LucideIcon;
	/** Colors the icon alone, such as the red sheet of an instruction. */
	iconTone?: 'danger';
	tone?: 'default' | 'danger';
	/** Set on every item of a menu that picks values: whether this value is picked. */
	checked?: boolean;
	/** Starts a named group of a sheet with this item. */
	groupHeading?: string;
	/** Draws a line above this item. */
	separated?: boolean;
};

/** Fits the longest entry of a file's menu in every language, in pixels. */
export const FILE_MENU_WIDTH = 280;

/** The same for the menu of a photo. */
export const PHOTO_MENU_WIDTH = 220;

/** An item runs `onselect`, or follows `href` and then runs `onselect`. */
export type ActionMenuItem = ActionMenuItemBase &
	(
		| { onselect: () => void; href?: never; newTab?: never }
		| {
				href: string;
				/** Opens the file in a new tab instead of downloading it. */
				newTab?: boolean;
				onselect?: () => void;
		  }
	);
