import type { LucideIcon } from '@lucide/svelte';

type ActionMenuItemBase = {
	label: string;
	icon?: LucideIcon;
	tone?: 'default' | 'danger';
	/** Set on every item of a menu that picks values: whether this value is picked. */
	checked?: boolean;
};

/**
 * An item runs `onselect`, or is a download link to `href` that runs `onselect` with its click,
 * which may take the download over.
 */
export type ActionMenuItem = ActionMenuItemBase &
	(
		| { onselect: () => void; href?: never }
		| { href: string; onselect?: (event: MouseEvent) => void }
	);
