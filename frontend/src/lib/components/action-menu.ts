import type { LucideIcon } from '@lucide/svelte';

type ActionMenuItemBase = {
	label: string;
	icon?: LucideIcon;
	tone?: 'default' | 'danger';
	/** Set on every item of a menu that picks values: whether this value is picked. */
	checked?: boolean;
};

/** An item runs `onselect`, or downloads `href` when it is a download link and then runs `onselect`. */
export type ActionMenuItem = ActionMenuItemBase &
	({ onselect: () => void; href?: never } | { href: string; onselect?: () => void });
