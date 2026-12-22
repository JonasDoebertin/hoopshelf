import { untrack } from 'svelte';
import { t } from '#lib/i18n/index.svelte.js';
import { showsPattern } from '#lib/navigation.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import type { UploadStore } from '#lib/stores/upload.svelte.js';

type WatchedUpload = Pick<UploadStore, 'phase' | 'job'>;

/**
 * Shows a toast with a link to the review when an upload finishes while nobody watches its
 * progress. Must be called during component initialisation.
 */
export function announceFinishedUploads(
	upload: WatchedUpload,
	isWatched: (patternId: number) => boolean,
	openReview: (patternId: number) => void
): void {
	let previousPhase = upload.phase;
	$effect(() => {
		const phase = upload.phase;
		const patternId = upload.job?.pattern_id ?? null;
		const finishedNow = previousPhase === 'processing' && phase === 'ready';
		previousPhase = phase;
		if (!finishedNow || patternId === null || untrack(() => isWatched(patternId))) return;
		untrack(() =>
			toasts.show(t('upload.ready.label'), {
				action: { label: t('upload.ready.review'), run: () => openReview(patternId) }
			})
		);
	});
}

/** Once she has the pattern of a ready upload open, the upload has nothing left to offer. */
export function closeOnItsPattern(
	upload: Pick<UploadStore, 'phase' | 'job' | 'dismiss'>,
	currentPath: () => string
): void {
	$effect(() => {
		const patternId = upload.phase === 'ready' ? (upload.job?.pattern_id ?? null) : null;
		if (patternId !== null && showsPattern(currentPath(), patternId)) {
			untrack(() => upload.dismiss());
		}
	});
}
