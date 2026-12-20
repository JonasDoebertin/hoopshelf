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
 * Shows a `<dialog>` as a modal while it is mounted and calls `onrequestclose`
 * when the person dismisses it with Escape or a click on the backdrop. When the
 * dialog goes away, focus returns to the element that had it before.
 */
export function modal(onrequestclose: () => void): Attachment<HTMLDialogElement> {
	return (dialog) => {
		const opener = document.activeElement;
		let pointerStartedOnBackdrop = false;

		const listeners = {
			keydown: (event: KeyboardEvent) => keepTabFocusInside(dialog, event),
			pointerdown: (event: PointerEvent) => {
				pointerStartedOnBackdrop = event.target === dialog;
			},
			click: (event: MouseEvent) => {
				if (pointerStartedOnBackdrop && event.target === dialog) onrequestclose();
				pointerStartedOnBackdrop = false;
			},
			cancel: (event: Event) => {
				event.preventDefault();
				onrequestclose();
			},
			close: () => onrequestclose()
		};

		for (const [type, listener] of Object.entries(listeners)) {
			dialog.addEventListener(type, listener as EventListener);
		}
		dialog.showModal();
		initialFocusTarget(dialog)?.focus();

		return () => {
			for (const [type, listener] of Object.entries(listeners)) {
				dialog.removeEventListener(type, listener as EventListener);
			}
			if (dialog.open) dialog.close();
			if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
		};
	};
}
