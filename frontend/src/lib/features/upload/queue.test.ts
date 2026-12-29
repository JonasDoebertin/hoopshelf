import { beforeEach, describe, expect, it } from 'vitest';
import type { components } from '#lib/api/schema.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { UploadItem } from '#lib/stores/upload-item.svelte.js';
import { finishedCount, itemsWithProblems, queueFraction, queueRow } from './queue.js';

type JobOut = components['schemas']['JobOut'];

const MB = 1024 * 1024;

function job(overrides: Partial<JobOut> = {}): JobOut {
	return {
		id: 'job-1',
		kind: 'ingest',
		state: 'queued',
		filename: 'Lebkuchen_Herz_Set.zip',
		size_bytes: 6 * MB,
		steps: [
			{ key: 'uploading', state: 'done', detail: {} },
			{ key: 'unpacking', state: 'pending', detail: {} }
		],
		pattern_id: null,
		result: null,
		error: null,
		...overrides
	};
}

function item(changes: Partial<Pick<UploadItem, 'phase' | 'job' | 'duplicate' | 'error'>> = {}) {
	return Object.assign(UploadItem.ofJob(job()), changes);
}

describe('queueRow', () => {
	beforeEach(() => setLocale('en'));

	it('tells how much of a ZIP is sent', () => {
		const uploading = item({ phase: 'uploading' });
		uploading.sentBytes = 3.1 * MB;

		expect(queueRow(item())).toMatchObject({ state: 'pending', detail: 'Waiting' });
		expect(queueRow(uploading)).toEqual({
			state: 'active',
			name: 'Lebkuchen_Herz_Set.zip',
			detail: 'Uploading · 3.1 of 6 MB',
			href: null
		});
	});

	it('names the step the server works on, or that the ZIP waits for its turn', () => {
		const drawing = job({
			state: 'running',
			steps: [
				{ key: 'unpacking', state: 'done', detail: {} },
				{ key: 'drawing_previews', state: 'active', detail: { done: 1, total: 2 } }
			]
		});
		const betweenSteps = job({ state: 'running' });

		expect(queueRow(item({ phase: 'processing', job: job() }))).toMatchObject({
			state: 'pending',
			detail: 'Uploaded, waiting'
		});
		expect(queueRow(item({ phase: 'processing', job: drawing }))).toMatchObject({
			state: 'active',
			detail: 'Drawing previews · 1 of 2 designs'
		});
		expect(queueRow(item({ phase: 'processing', job: betweenSteps })).detail).toBe('Unpacking');
	});

	it('leads from a finished ZIP to its pattern', () => {
		const result = {
			title: 'Snowflake Ornaments',
			design_count: 6,
			format_count: 4,
			has_duplicate_files: false
		};
		const existing = [{ id: 7, status: 'saved' }] as components['schemas']['PatternSummary'][];
		const duplicate = { existing, uploaded_at: '2026-12-18T10:00:00Z' };

		expect(
			queueRow(item({ phase: 'ready', job: job({ state: 'done', pattern_id: 4, result }) }))
		).toEqual({
			state: 'ready',
			name: 'Snowflake Ornaments',
			detail: '6 designs · 4 formats',
			href: '/patterns/4/review'
		});
		expect(queueRow(item({ phase: 'duplicate', duplicate }))).toEqual({
			state: 'duplicate',
			name: 'Lebkuchen_Herz_Set.zip',
			detail: 'Already in your library',
			href: '/patterns/7'
		});
	});

	it('warns instead of reporting a failure when a pattern was still added', () => {
		const damaged = { code: 'damaged_zip', params: {} };
		const stopped = { code: 'internal_error', params: {} };

		expect(queueRow(item({ phase: 'failed', error: damaged }))).toMatchObject({
			state: 'failed',
			detail: 'This ZIP is damaged and can’t be unpacked.',
			href: null
		});
		expect(
			queueRow(item({ phase: 'failed', error: stopped, job: job({ pattern_id: 5 }) }))
		).toMatchObject({ state: 'warning', href: '/patterns/5/review' });
	});
});

describe('the queue as a whole', () => {
	const items = [
		item({ phase: 'ready' }),
		item({ phase: 'duplicate' }),
		item({ phase: 'processing', job: job() }),
		item()
	];

	it('adds the parts of all ZIPs up to one progress', () => {
		expect(queueFraction(items)).toBe((1 + 1 + 0.5 + 0) / 4);
		expect(queueFraction([])).toBe(0);
		expect(finishedCount(items)).toBe(2);
	});

	it('lists what did not simply become a new pattern', () => {
		const failed = item({ phase: 'failed' });

		expect(itemsWithProblems([...items, failed])).toEqual([items[1], failed]);
	});
});
