import { flushSync } from 'svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { components } from '#lib/api/schema.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import type { UploadPhase } from '#lib/stores/upload.svelte.js';
import { announceFinishedUploads, closeOnItsPattern } from './ready-toast.svelte.js';

type JobOut = components['schemas']['JobOut'];

const finishedJob = { pattern_id: 3 } as JobOut;

function watch(watched: boolean) {
	const upload = $state<{ phase: UploadPhase; job: JobOut | null }>({
		phase: 'processing',
		job: null
	});
	const openReview = vi.fn<(patternId: number) => void>();
	const isWatched = vi.fn<(patternId: number) => boolean>(() => watched);
	const stop = $effect.root(() => announceFinishedUploads(upload, isWatched, openReview));
	flushSync();
	return { upload, openReview, isWatched, stop };
}

function finish(upload: { phase: UploadPhase; job: JobOut | null }) {
	upload.job = finishedJob;
	upload.phase = 'ready';
	flushSync();
}

afterEach(() => toasts.clear());

describe('announceFinishedUploads', () => {
	it('offers the review when an upload nobody watches is ready', () => {
		const { upload, openReview, stop } = watch(false);

		finish(upload);

		expect(toasts.items.map((toast) => toast.text)).toEqual(['Ready to review']);
		const [toast] = toasts.items;
		expect(toast.action?.label).toBe('Review now');
		toast.action?.run();
		expect(openReview).toHaveBeenCalledWith(3);
		stop();
	});

	it('stays quiet while the progress or the pattern is on screen', () => {
		const { upload, isWatched, stop } = watch(true);

		finish(upload);

		expect(toasts.items).toEqual([]);
		expect(isWatched).toHaveBeenCalledWith(3);
		stop();
	});

	it('stays quiet when a finished upload is picked up again', () => {
		const { upload, stop } = watch(false);
		upload.phase = 'idle';
		flushSync();

		finish(upload);

		expect(toasts.items).toEqual([]);
		stop();
	});
});

describe('closeOnItsPattern', () => {
	function follow(pathname: string) {
		const upload = $state<{ phase: UploadPhase; job: JobOut | null }>({
			phase: 'processing',
			job: null
		});
		const location = $state({ pathname });
		const dismiss = vi.fn(() => {
			upload.phase = 'idle';
			upload.job = null;
		});
		const watched = {
			get phase() {
				return upload.phase;
			},
			get job() {
				return upload.job;
			},
			dismiss
		};
		const stop = $effect.root(() => closeOnItsPattern(watched, () => location.pathname));
		flushSync();
		return { upload, location, dismiss, stop };
	}

	it('closes a ready upload once its pattern is open', () => {
		for (const pathname of ['/patterns/3/review', '/patterns/3/edit', '/patterns/3']) {
			const { upload, dismiss, stop } = follow(pathname);

			finish(upload);

			expect(dismiss).toHaveBeenCalledOnce();
			stop();
		}
	});

	it('closes a ready upload when she opens its pattern later', () => {
		const { upload, location, dismiss, stop } = follow('/');
		finish(upload);
		expect(dismiss).not.toHaveBeenCalled();

		location.pathname = '/patterns/3/review';
		flushSync();

		expect(dismiss).toHaveBeenCalledOnce();
		stop();
	});

	it('keeps a ready upload while another pattern is open', () => {
		const { upload, dismiss, stop } = follow('/patterns/33/review');

		finish(upload);

		expect(dismiss).not.toHaveBeenCalled();
		stop();
	});
});
