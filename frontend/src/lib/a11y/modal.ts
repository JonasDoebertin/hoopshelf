import type { Attachment } from 'svelte/attachments';

const FOCUSABLE = [
	'a[href]',
	'button:not([disabled])',
	'input:not([disabled])',
	'select:not([disabled])',
	'textarea:not([disabled])',
	'[tabindex]:not([tabindex="-1"])'
].join(',');

export function focusableElements(container: HTMLElement): HTMLElement[] {
	return [...container.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(
		(element) => element.checkVisibility() && !element.closest('[inert]')
	);
}

function keepTabFocusInside(dialog: HTMLDialogElement, event: KeyboardEvent): void {
	if (event.key !== 'Tab') return;
	const focusable = focusableElements(dialog);
	if (focusable.length === 0) {
		event.preventDefault();
		return;
	}
	const first = focusable[0];
	const last = focusable[focusable.length - 1];
	const active = document.activeElement;
	if (event.shiftKey && (active === first || !dialog.contains(active))) {
		event.preventDefault();
		last.focus();
	} else if (!event.shiftKey && (active === last || !dialog.contains(active))) {
		event.preventDefault();
		first.focus();
	}
}

function initialFocusTarget(dialog: HTMLDialogElement): HTMLElement | undefined {
	return dialog.querySelector<HTMLElement>('[data-initial-focus]') ?? focusableElements(dialog)[0];
}

/**
 * Shows a `<dialog>` as a modal while it is mounted. A click on the backdrop
 * closes it, and focus goes back to the element that had it before.
 */
export const modal: Attachment<HTMLDialogElement> = (dialog) => {
	const opener = document.activeElement;
	const onKeydown = (event: KeyboardEvent) => keepTabFocusInside(dialog, event);

	const onClick = (event: MouseEvent) => {
		if (event.target === dialog) dialog.close();
	};

	dialog.addEventListener('keydown', onKeydown);
	dialog.addEventListener('click', onClick);
	dialog.showModal();
	initialFocusTarget(dialog)?.focus();

	return () => {
		dialog.removeEventListener('keydown', onKeydown);
		dialog.removeEventListener('click', onClick);
		if (dialog.open) dialog.close();
		if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
	};
};
