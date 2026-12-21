import { untrack } from 'svelte';
import { t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import type { UploadStore } from '#lib/stores/upload.svelte.js';

type WatchedUpload = Pick<UploadStore, 'phase' | 'job'>;

/**
 * Shows a toast with a link to the review when an upload finishes while nobody watches its
 * progress. Must be called during component initialisation.
 */
export function announceFinishedUploads(
	upload: WatchedUpload,
	isWatched: () => boolean,
	openReview: (patternId: number) => void
): void {
	let previousPhase = upload.phase;
	$effect(() => {
		const phase = upload.phase;
		const patternId = upload.job?.pattern_id ?? null;
		const finishedNow = previousPhase === 'processing' && phase === 'ready';
		previousPhase = phase;
		if (!finishedNow || patternId === null || untrack(isWatched)) return;
		untrack(() =>
			toasts.show(t('upload.ready.label'), {
				action: { label: t('upload.ready.review'), run: () => openReview(patternId) }
			})
		);
	});
}
