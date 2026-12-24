import type { components } from '#lib/api/schema.js';
import { formatBytes } from '#lib/format/format.js';
import { t } from '#lib/i18n/index.svelte.js';
import type { ProgressStepState } from './ProgressStep.svelte';

type JobOut = components['schemas']['JobOut'];
type JobStep = components['schemas']['JobStepOut'];

export type UploadTransfer = {
	sentBytes: number;
	totalBytes: number;
	secondsLeft: number | null;
};

export type UploadStepRow = {
	key: JobStep['key'];
	state: ProgressStepState;
	label: string;
	detail: string | null;
	fraction: number;
};

const HIDDEN_STEPS = new Set<JobStep['key']>(['checking_duplicates']);

const STEPS_WHILE_UPLOADING: JobStep[] = [
	{ key: 'uploading', state: 'active', detail: {} },
	{ key: 'unpacking', state: 'pending', detail: {} },
	{ key: 'reading_designs', state: 'pending', detail: {} },
	{ key: 'drawing_previews', state: 'pending', detail: {} }
];

function count(step: JobStep, name: string): number | null {
	const value = step.detail[name];
	return typeof value === 'number' ? value : null;
}

export function transferText({ sentBytes, totalBytes, secondsLeft }: UploadTransfer): string {
	const size = formatBytes(totalBytes);
	if (secondsLeft === null || sentBytes >= totalBytes) return size;
	return t('upload.detail.secondsLeft', { size, count: secondsLeft });
}

export function designsInFormats(designCount: number, formatCount: number) {
	return {
		designs: t('pattern.designs', { count: designCount }),
		formats: t('upload.formats', { count: formatCount })
	};
}

function detailText(step: JobStep, transfer: UploadTransfer): string | null {
	if (step.state === 'pending') return t('upload.detail.waiting');
	switch (step.key) {
		case 'uploading':
			return step.state === 'active' ? transferText(transfer) : formatBytes(transfer.totalBytes);
		case 'unpacking': {
			const files = count(step, 'file_count');
			return files === null ? null : t('upload.detail.filesFound', { count: files });
		}
		case 'reading_designs': {
			const designs = count(step, 'design_count');
			const formats = count(step, 'format_count');
			if (designs === null || formats === null) return null;
			return t('upload.detail.designsInFormats', designsInFormats(designs, formats));
		}
		case 'drawing_previews': {
			const done = count(step, 'done');
			const total = count(step, 'total');
			if (done === null || total === null) return null;
			return t('upload.detail.designsDrawn', { done, count: total });
		}
		case 'ai_suggestions':
			return step.state === 'active' ? t('upload.stepState.active') : null;
		default:
			return null;
	}
}

function fractionOf(step: JobStep, transfer: UploadTransfer): number {
	if (step.state === 'done' || step.state === 'skipped') return 1;
	if (step.state !== 'active') return 0;
	if (step.key === 'uploading' && transfer.totalBytes > 0) {
		return transfer.sentBytes / transfer.totalBytes;
	}
	const done = count(step, 'done');
	const total = count(step, 'total');
	return done !== null && total ? done / total : 0;
}

export function uploadStepRows(job: JobOut | null, transfer: UploadTransfer): UploadStepRow[] {
	const steps = job
		? job.steps.filter((step) => !HIDDEN_STEPS.has(step.key))
		: STEPS_WHILE_UPLOADING;
	return steps.map((step) => ({
		key: step.key,
		state: step.state,
		label: t(`upload.step.${step.key}`),
		detail: detailText(step, transfer),
		fraction: fractionOf(step, transfer)
	}));
}

export function overallFraction(rows: UploadStepRow[]): number {
	if (rows.length === 0) return 0;
	return rows.reduce((sum, row) => sum + row.fraction, 0) / rows.length;
}

export function duplicateZipRows(totalBytes: number): UploadStepRow[] {
	return [
		{
			key: 'uploading',
			state: 'done',
			label: t('upload.step.uploading'),
			detail: formatBytes(totalBytes),
			fraction: 1
		},
		{
			key: 'checking_duplicates',
			state: 'done',
			label: t('upload.step.checking_duplicates'),
			detail: t('upload.detail.sameZip'),
			fraction: 1
		}
	];
}
