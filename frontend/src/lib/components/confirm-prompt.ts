import type { Snippet } from 'svelte';
import type { LucideIcon } from '@lucide/svelte';

export type ConfirmPromptProps = {
	open?: boolean;
	title: string;
	text?: string;
	confirmLabel?: string;
	cancelLabel?: string;
	tone?: 'default' | 'danger';
	/** Replaces the tone's icon on the confirm button. */
	confirmIcon?: LucideIcon;
	confirmDisabled?: boolean;
	/** A file name as the title, set in the monospace font. */
	fileTitle?: boolean;
	confirming?: boolean;
	/** Without it, the bottom sheet only offers Cancel. */
	onconfirm?: () => void;
	oncancel?: () => void;
	children?: Snippet;
};
