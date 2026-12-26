import { flushSync } from 'svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { toasts } from '#lib/stores/toasts.svelte.js';
import type { UploadItem } from '#lib/stores/upload-item.svelte.js';
import { announceFinishedUploads, closeOnItsPattern } from './ready-toast.svelte.js';

type Uploads = Parameters<typeof announceFinishedUploads>[0];

function upload(phase: UploadItem['phase']): UploadItem {
	return { phase, patternId: 3 } as UploadItem;
}

function watch(watched: boolean, single: UploadItem | null = upload('processing')) {
	const uploads = $state<Uploads>({ busy: true, single, newPatternCount: 0 });
	const openReview = vi.fn<(patternId: number | null) => void>();
	const isWatched = vi.fn<(patternId: number | null) => boolean>(() => watched);
	const stop = $effect.root(() => announceFinishedUploads(uploads, isWatched, openReview));
	flushSync();
	return { uploads, openReview, isWatched, stop };
}

function finish(uploads: Uploads, result: Omit<Uploads, 'busy'>) {
	Object.assign(uploads, { ...result, busy: false });
	flushSync();
}

const oneReady = { single: upload('ready'), newPatternCount: 1 };

afterEach(() => toasts.clear());

describe('announceFinishedUploads', () => {
	it('offers the review when an upload nobody watches is ready', () => {
		const { uploads, openReview, stop } = watch(false);

		finish(uploads, oneReady);

		expect(toasts.items.map((toast) => toast.text)).toEqual(['Ready to review']);
		const [toast] = toasts.items;
		expect(toast.action?.label).toBe('Review now');
		toast.action?.run();
		expect(openReview).toHaveBeenCalledWith(3);
		stop();
	});

	it('names no single pattern when several uploads are finished', () => {
		const { uploads, openReview, stop } = watch(false, null);

		finish(uploads, { single: null, newPatternCount: 2 });

		expect(toasts.items).toHaveLength(1);
		toasts.items[0].action?.run();
		expect(openReview).toHaveBeenCalledWith(null);
		stop();
	});

	it('stays quiet when the uploads brought nothing new', () => {
		const { uploads, stop } = watch(false, null);

		finish(uploads, { single: null, newPatternCount: 0 });

		expect(toasts.items).toEqual([]);
		stop();
	});

	it('stays quiet while the progress or the pattern is on screen', () => {
		const { uploads, isWatched, stop } = watch(true);

		finish(uploads, oneReady);

		expect(toasts.items).toEqual([]);
		expect(isWatched).toHaveBeenCalledWith(3);
		stop();
	});

	it('stays quiet when a finished upload is picked up again', () => {
		const { uploads, stop } = watch(false);
		finish(uploads, { single: null, newPatternCount: 0 });

		finish(uploads, oneReady);

		expect(toasts.items).toEqual([]);
		stop();
	});
});

describe('closeOnItsPattern', () => {
	function follow(pathname: string) {
		const uploads = $state<{ single: UploadItem | null }>({ single: upload('processing') });
		const location = $state({ pathname });
		const dismiss = vi.fn(() => {
			uploads.single = null;
		});
		const watched = {
			get single() {
				return uploads.single;
			},
			dismiss
		};
		const stop = $effect.root(() => closeOnItsPattern(watched, () => location.pathname));
		flushSync();
		return { uploads, location, dismiss, stop };
	}

	function finishSingle(uploads: { single: UploadItem | null }) {
		uploads.single = upload('ready');
		flushSync();
	}

	it('closes a ready upload once its pattern is open', () => {
		for (const pathname of ['/patterns/3/review', '/patterns/3/edit', '/patterns/3']) {
			const { uploads, dismiss, stop } = follow(pathname);

			finishSingle(uploads);

			expect(dismiss).toHaveBeenCalledOnce();
			stop();
		}
	});

	it('closes a ready upload when its pattern is opened later', () => {
		const { uploads, location, dismiss, stop } = follow('/');
		finishSingle(uploads);
		expect(dismiss).not.toHaveBeenCalled();

		location.pathname = '/patterns/3/review';
		flushSync();

		expect(dismiss).toHaveBeenCalledOnce();
		stop();
	});

	it('keeps a ready upload while another pattern is open', () => {
		const { uploads, dismiss, stop } = follow('/patterns/33/review');

		finishSingle(uploads);

		expect(dismiss).not.toHaveBeenCalled();
		stop();
	});
});
