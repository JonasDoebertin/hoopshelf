import type { LucideIcon } from '@lucide/svelte';

type ActionMenuItemBase = {
	label: string;
	icon?: LucideIcon;
	tone?: 'default' | 'danger';
};

/** An item runs `onselect`, or downloads `href` when it is a download link. */
export type ActionMenuItem = ActionMenuItemBase &
	({ onselect: () => void; href?: never } | { href: string; onselect?: never });
