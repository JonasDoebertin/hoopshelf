import { untrack } from 'svelte';
import { t } from '#lib/i18n/index.svelte.js';
import { showsPattern } from '#lib/navigation.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import type { UploadStore } from '#lib/stores/upload.svelte.js';

type WatchedUploads = Pick<UploadStore, 'busy' | 'single' | 'newPatternCount'>;

/** The one pattern the uploads brought, or null when there are several to choose from. */
function readyPatternId({ single }: Pick<UploadStore, 'single'>): number | null {
	return single?.phase === 'ready' ? single.patternId : null;
}

/**
 * Shows a toast with a link to the review when the uploads finish while nobody watches their
 * progress. Must be called during component initialisation.
 */
export function announceFinishedUploads(
	uploads: WatchedUploads,
	isWatched: (patternId: number | null) => boolean,
	openReview: (patternId: number | null) => void
): void {
	let wasBusy = uploads.busy;
	$effect(() => {
		const { busy } = uploads;
		const finishedNow = wasBusy && !busy;
		wasBusy = busy;
		if (!finishedNow) return;
		untrack(() => {
			const patternId = readyPatternId(uploads);
			const hasNews = patternId !== null || (!uploads.single && uploads.newPatternCount > 0);
			if (!hasNews || isWatched(patternId)) return;
			toasts.show(t('upload.ready.label'), {
				action: { label: t('upload.ready.review'), run: () => openReview(patternId) }
			});
		});
	});
}

/** Once the pattern of a single ready upload is open, the upload has nothing left to offer. */
export function closeOnItsPattern(
	uploads: Pick<UploadStore, 'single' | 'dismiss'>,
	currentPath: () => string
): void {
	$effect(() => {
		const patternId = readyPatternId(uploads);
		if (patternId !== null && showsPattern(currentPath(), patternId)) {
			untrack(() => uploads.dismiss());
		}
	});
}
