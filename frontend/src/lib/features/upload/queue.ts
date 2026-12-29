import { designsInFormats, overallFraction, uploadStepRows } from '#lib/components/upload-steps.js';
import { formatBytes, formatBytesWithin } from '#lib/format/format.js';
import { t } from '#lib/i18n/index.svelte.js';
import { patternPath, patternReviewPath } from '#lib/navigation.js';
import type { UploadItem } from '#lib/stores/upload-item.svelte.js';
import { uploadFailureMessage } from './failure.js';

export type QueueRowState = 'pending' | 'active' | 'ready' | 'duplicate' | 'failed' | 'warning';

export type QueueRow = {
	state: QueueRowState;
	name: string;
	detail: string;
	href: string | null;
};

function withDetail(step: string, detail: string | null): string {
	return detail === null ? step : t('upload.queue.step', { step, detail });
}

function transferDetail(item: UploadItem): string {
	const transferred = t('upload.queue.transferred', {
		sent: formatBytesWithin(item.sentBytes, item.totalBytes),
		total: formatBytes(item.totalBytes)
	});
	return withDetail(t('upload.step.uploading'), transferred);
}

function processingDetail(item: UploadItem): string {
	const steps = uploadStepRows(item.job, item);
	const active = steps.find((step) => step.state === 'active');
	if (active) return withDetail(active.label, active.detail);
	return (steps.find((step) => step.state === 'pending') ?? steps.at(-1))?.label ?? '';
}

export function queueRow(item: UploadItem): QueueRow {
	const { filename: name } = item;
	switch (item.phase) {
		case 'waiting':
			return { state: 'pending', name, detail: t('upload.detail.waiting'), href: null };
		case 'uploading':
			return { state: 'active', name, detail: transferDetail(item), href: null };
		case 'processing':
			if (item.job?.state === 'queued') {
				return { state: 'pending', name, detail: t('upload.queue.uploaded'), href: null };
			}
			return { state: 'active', name, detail: processingDetail(item), href: null };
		case 'ready': {
			const result = item.job?.result;
			return {
				state: 'ready',
				name: result?.title ?? name,
				detail: t(
					'upload.ready.summary',
					designsInFormats(result?.design_count ?? 0, result?.format_count ?? 0)
				),
				href: item.patternId === null ? null : patternReviewPath(item.patternId)
			};
		}
		case 'duplicate':
			return {
				state: 'duplicate',
				name,
				detail: t('upload.queue.alreadyInLibrary'),
				href: item.duplicate && patternPath(item.duplicate.existing[0])
			};
		case 'failed':
			return {
				state: item.patternId === null ? 'failed' : 'warning',
				name: item.job?.result?.title ?? name,
				detail: item.error ? uploadFailureMessage(item.error, item.patternId) : '',
				href: item.patternId === null ? null : patternReviewPath(item.patternId)
			};
	}
}

function fractionOf(item: UploadItem): number {
	if (item.phase === 'waiting') return 0;
	return item.unfinished ? overallFraction(uploadStepRows(item.job, item)) : 1;
}

export function queueFraction(items: UploadItem[]): number {
	if (items.length === 0) return 0;
	return items.reduce((sum, item) => sum + fractionOf(item), 0) / items.length;
}

export function finishedCount(items: UploadItem[]): number {
	return items.filter((item) => !item.unfinished).length;
}

/** The ZIPs that did not simply become a new pattern. */
export function itemsWithProblems(items: UploadItem[]): UploadItem[] {
	return items.filter((item) => item.phase === 'duplicate' || item.phase === 'failed');
}
