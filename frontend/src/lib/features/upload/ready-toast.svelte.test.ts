import { flushSync } from 'svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { components } from '#lib/api/schema.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import type { UploadPhase } from '#lib/stores/upload.svelte.js';
import { announceFinishedUploads } from './ready-toast.svelte.js';

type JobOut = components['schemas']['JobOut'];

const finishedJob = { pattern_id: 3 } as JobOut;

function watch(watched: boolean) {
	const upload = $state<{ phase: UploadPhase; job: JobOut | null }>({
		phase: 'processing',
		job: null
	});
	const openReview = vi.fn<(patternId: number) => void>();
	const stop = $effect.root(() => announceFinishedUploads(upload, () => watched, openReview));
	flushSync();
	return { upload, openReview, stop };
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

	it('stays quiet while the progress is on screen', () => {
		const { upload, stop } = watch(true);

		finish(upload);

		expect(toasts.items).toEqual([]);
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
