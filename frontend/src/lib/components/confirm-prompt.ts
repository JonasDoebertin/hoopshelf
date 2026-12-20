import type { Snippet } from 'svelte';

export type ConfirmPromptProps = {
	open?: boolean;
	title: string;
	text?: string;
	confirmLabel?: string;
	cancelLabel?: string;
	tone?: 'default' | 'danger';
	confirming?: boolean;
	onconfirm?: () => void;
	oncancel?: () => void;
	children?: Snippet;
};
