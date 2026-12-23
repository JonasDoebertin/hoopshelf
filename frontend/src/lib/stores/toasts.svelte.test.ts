import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { toasts } from './toasts.svelte';

describe('toasts', () => {
	beforeEach(() => {
		vi.useFakeTimers();
	});

	afterEach(() => {
		toasts.clear();
		vi.useRealTimers();
	});

	it('shows a toast and hides it after its duration', () => {
		toasts.show('Pattern saved to your library.', { duration: 1000 });
		expect(toasts.items.map((toast) => toast.text)).toEqual(['Pattern saved to your library.']);

		vi.advanceTimersByTime(1000);

		expect(toasts.items).toEqual([]);
	});

	it('shows the same message only once while it is still showing', () => {
		const first = toasts.show('Enter the password to continue.', { tone: 'danger' });
		const again = toasts.show('Enter the password to continue.', { tone: 'danger' });
		toasts.show('Enter the password to continue.');

		expect(again).toBe(first);
		expect(toasts.items.map(({ text, tone }) => [text, tone])).toEqual([
			['Enter the password to continue.', 'danger'],
			['Enter the password to continue.', 'default']
		]);
	});

	it('keeps a toast without duration until it is dismissed', () => {
		const id = toasts.show('Autumn-Leaves-Set_EXP.zip · 6 files', { duration: 0 });
		vi.advanceTimersByTime(60_000);
		expect(toasts.items).toHaveLength(1);

		toasts.dismiss(id);

		expect(toasts.items).toEqual([]);
	});

	it('hides a toast after five seconds by default', () => {
		toasts.show('Pattern saved to your library.');
		vi.advanceTimersByTime(4999);
		expect(toasts.items).toHaveLength(1);

		vi.advanceTimersByTime(1);

		expect(toasts.items).toEqual([]);
	});

	it('gives a toast with an action more time', () => {
		toasts.show('Pattern deleted.', { action: { label: 'Undo', run: () => undefined } });
		vi.advanceTimersByTime(9999);
		expect(toasts.items).toHaveLength(1);

		vi.advanceTimersByTime(1);

		expect(toasts.items).toEqual([]);
	});

	it('keeps the action of a toast', () => {
		const run = vi.fn();
		toasts.show('Pattern deleted.', { action: { label: 'Undo', run } });

		toasts.items[0].action?.run();

		expect(run).toHaveBeenCalledOnce();
	});

	it('waits while the pointer rests on the toasts and then takes the time it had left', () => {
		toasts.show('Pattern saved to your library.', { duration: 1000 });
		vi.advanceTimersByTime(600);

		toasts.hold('hover');
		vi.advanceTimersByTime(10_000);
		expect(toasts.items).toHaveLength(1);

		toasts.release('hover');
		vi.advanceTimersByTime(399);
		expect(toasts.items).toHaveLength(1);
		vi.advanceTimersByTime(1);
		expect(toasts.items).toEqual([]);
	});

	it('keeps waiting while focus is still inside after the pointer left', () => {
		toasts.show('Pattern deleted.', { duration: 1000 });
		toasts.hold('hover');
		toasts.hold('focus');

		toasts.release('hover');
		vi.advanceTimersByTime(5000);
		expect(toasts.items).toHaveLength(1);

		toasts.release('focus');
		vi.advanceTimersByTime(1000);
		expect(toasts.items).toEqual([]);
	});

	it('lets a toast shown during a hold wait as well', () => {
		toasts.hold('focus');
		toasts.show('Pattern saved to your library.', { duration: 1000 });
		vi.advanceTimersByTime(5000);
		expect(toasts.items).toHaveLength(1);

		toasts.release('focus');
		vi.advanceTimersByTime(1000);
		expect(toasts.items).toEqual([]);
	});

	it('forgets a hold when the last toast goes, so a later toast still expires', () => {
		const id = toasts.show('Pattern deleted.', { duration: 0 });
		toasts.hold('focus');
		toasts.dismiss(id);

		toasts.show('Pattern saved to your library.', { duration: 1000 });
		vi.advanceTimersByTime(1000);

		expect(toasts.items).toEqual([]);
	});
});
