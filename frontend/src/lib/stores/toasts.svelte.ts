const DEFAULT_DURATION_MS = 5000;
const DEFAULT_DURATION_WITH_ACTION_MS = 10000;

export type ToastAction = {
	label: string;
	run: () => void;
};

export type ToastTone = 'default' | 'download' | 'warning' | 'danger';

export type ToastMessage = {
	id: number;
	text: string;
	tone: ToastTone;
	action?: ToastAction;
};

type ShowOptions = {
	action?: ToastAction;
	duration?: number;
	tone?: ToastTone;
};

/** Why the toasts wait: the pointer rests on them or focus is inside them. */
export type ToastHold = 'hover' | 'focus';

type Timer = {
	remaining: number;
	startedAt: number;
	handle?: ReturnType<typeof setTimeout>;
};

class Toasts {
	items = $state<ToastMessage[]>([]);
	#nextId = 1;
	#timers = new Map<number, Timer>();
	#holds = new Set<ToastHold>();

	/** A message that is already showing, as when several requests fail alike, shows only once. */
	show(text: string, { action, duration, tone = 'default' }: ShowOptions = {}): number {
		const showing = action
			? undefined
			: this.items.find((toast) => !toast.action && toast.text === text && toast.tone === tone);
		if (showing) return showing.id;
		const id = this.#nextId++;
		const timeout = duration ?? (action ? DEFAULT_DURATION_WITH_ACTION_MS : DEFAULT_DURATION_MS);
		this.items.push({ id, text, tone, action });
		if (timeout > 0) {
			const timer: Timer = { remaining: timeout, startedAt: 0 };
			this.#timers.set(id, timer);
			if (this.#holds.size === 0) this.#start(id, timer);
		}
		return id;
	}

	dismiss(id: number): void {
		clearTimeout(this.#timers.get(id)?.handle);
		this.#timers.delete(id);
		this.items = this.items.filter((toast) => toast.id !== id);
		if (this.items.length === 0) this.#holds.clear();
	}

	clear(): void {
		for (const toast of this.items) this.dismiss(toast.id);
		this.#holds.clear();
	}

	/** Stops every toast from going away while she reads or uses it. */
	hold(reason: ToastHold): void {
		if (this.#holds.size === 0) {
			for (const timer of this.#timers.values()) this.#stop(timer);
		}
		this.#holds.add(reason);
	}

	/** Lets the toasts go away again, each after the time it had left. */
	release(reason: ToastHold): void {
		if (!this.#holds.delete(reason) || this.#holds.size > 0) return;
		for (const [id, timer] of this.#timers) this.#start(id, timer);
	}

	#start(id: number, timer: Timer): void {
		timer.startedAt = Date.now();
		timer.handle = setTimeout(() => this.dismiss(id), timer.remaining);
	}

	#stop(timer: Timer): void {
		clearTimeout(timer.handle);
		timer.handle = undefined;
		timer.remaining -= Date.now() - timer.startedAt;
	}
}

export const toasts = new Toasts();
