const DEFAULT_DURATION_MS = 5000;

export type ToastAction = {
	label: string;
	run: () => void;
};

export type ToastMessage = {
	id: number;
	text: string;
	action?: ToastAction;
};

type ShowOptions = {
	action?: ToastAction;
	duration?: number;
};

class Toasts {
	items = $state<ToastMessage[]>([]);
	#nextId = 1;
	#timers = new Map<number, ReturnType<typeof setTimeout>>();

	show(text: string, { action, duration = DEFAULT_DURATION_MS }: ShowOptions = {}): number {
		const id = this.#nextId++;
		this.items.push({ id, text, action });
		if (duration > 0) {
			this.#timers.set(
				id,
				setTimeout(() => this.dismiss(id), duration)
			);
		}
		return id;
	}

	dismiss(id: number): void {
		clearTimeout(this.#timers.get(id));
		this.#timers.delete(id);
		this.items = this.items.filter((toast) => toast.id !== id);
	}

	clear(): void {
		for (const toast of this.items) this.dismiss(toast.id);
	}
}

export const toasts = new Toasts();
