const DEFAULT_DURATION_MS = 5000;
const DEFAULT_DURATION_WITH_ACTION_MS = 10000;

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

	show(text: string, { action, duration }: ShowOptions = {}): number {
		const id = this.#nextId++;
		const timeout = duration ?? (action ? DEFAULT_DURATION_WITH_ACTION_MS : DEFAULT_DURATION_MS);
		this.items.push({ id, text, action });
		if (timeout > 0) {
			this.#timers.set(
				id,
				setTimeout(() => this.dismiss(id), timeout)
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
