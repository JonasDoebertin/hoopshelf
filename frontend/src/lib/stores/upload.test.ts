import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { components } from '#lib/api/schema.js';
import { UploadFailure, type UploadAnswer } from '#lib/api/upload.js';
import { toasts } from './toasts.svelte.js';
import { estimateSecondsLeft } from './upload-item.svelte.js';
import { UploadStore, type UploadDependencies } from './upload.svelte.js';

vi.mock('$app/navigation', () => ({
	goto: vi.fn(() => Promise.resolve()),
	invalidate: vi.fn(() => Promise.resolve())
}));

type JobOut = components['schemas']['JobOut'];
type PatternSummary = components['schemas']['PatternSummary'];

const MB = 1024 * 1024;

function job(overrides: Partial<JobOut> = {}): JobOut {
	return {
		id: 'job-1',
		kind: 'ingest',
		state: 'queued',
		filename: 'Herbstblaetter_2026.zip',
		size_bytes: 6 * MB,
		steps: [
			{ key: 'uploading', state: 'done', detail: {} },
			{ key: 'unpacking', state: 'pending', detail: {} },
			{ key: 'reading_designs', state: 'pending', detail: {} },
			{ key: 'checking_duplicates', state: 'pending', detail: {} },
			{ key: 'drawing_previews', state: 'pending', detail: {} }
		],
		pattern_id: null,
		result: null,
		error: null,
		...overrides
	};
}

const existingPattern: PatternSummary = {
	id: 7,
	title: 'Autumn Leaves Set',
	category: null,
	cover: null,
	created_at: '2026-12-18T10:00:00Z',
	design_count: 6,
	formats: ['PES'],
	has_preferred_format: true,
	match: null,
	preferred_format: 'PES',
	status: 'saved',
	tags: []
};

const duplicateZip: components['schemas']['UploadDuplicate'] = {
	outcome: 'duplicate_zip',
	uploaded_at: '2026-12-18T10:00:00Z',
	existing: [existingPattern]
};

function zip(name = 'Herbstblaetter_2026.zip', size = 6 * MB): File {
	return new File([new Uint8Array(size)], name, { type: 'application/zip' });
}

function jobAwaitingSuggestions(overrides: Partial<JobOut> = {}): JobOut {
	const done = { detail: {}, state: 'done' } as const;
	return job({
		state: 'running',
		pattern_id: 4,
		result: {
			title: 'Autumn Leaves Set',
			design_count: 6,
			format_count: 4,
			has_duplicate_files: false
		},
		steps: [
			{ key: 'uploading', ...done },
			{ key: 'unpacking', ...done },
			{ key: 'reading_designs', ...done },
			{ key: 'checking_duplicates', ...done },
			{ key: 'drawing_previews', ...done },
			{ key: 'ai_suggestions', state: 'active', detail: {} }
		],
		...overrides
	});
}

function deferred<T>() {
	let resolve!: (value: T) => void;
	let reject!: (reason: unknown) => void;
	const promise = new Promise<T>((done, fail) => {
		resolve = done;
		reject = fail;
	});
	return { promise, resolve, reject };
}

function fakeDependencies(overrides: Partial<UploadDependencies> = {}) {
	return {
		uploadZip: vi.fn<UploadDependencies['uploadZip']>(() => new Promise(() => {})),
		getJob: vi.fn<UploadDependencies['getJob']>(() => Promise.resolve(job({ state: 'running' }))),
		listJobs: vi.fn<UploadDependencies['listJobs']>(() => Promise.resolve([])),
		refreshLibrary: vi.fn<UploadDependencies['refreshLibrary']>(() => Promise.resolve()),
		...overrides
	};
}

describe('upload store', () => {
	beforeEach(() => {
		vi.useFakeTimers();
	});

	afterEach(() => {
		vi.clearAllTimers();
		vi.useRealTimers();
		toasts.clear();
	});

	it('refuses a file that is not a ZIP without contacting the server', async () => {
		const dependencies = fakeDependencies();
		const store = new UploadStore(dependencies);

		await store.start([new File(['photo'], 'photo.jpg')]);

		expect(store.single?.phase).toBe('failed');
		expect(store.single?.error?.code).toBe('not_a_zip');
		expect(dependencies.uploadZip).not.toHaveBeenCalled();
	});

	it('moves an accepted upload through processing to ready, polling every 500 ms', async () => {
		const answer = deferred<UploadAnswer>();
		const dependencies = fakeDependencies({
			uploadZip: vi.fn<UploadDependencies['uploadZip']>((_file, onProgress) => {
				onProgress(2 * MB, 6 * MB);
				return answer.promise;
			}),
			getJob: vi
				.fn<UploadDependencies['getJob']>()
				.mockResolvedValueOnce(job({ state: 'running' }))
				.mockResolvedValueOnce(
					job({
						state: 'done',
						pattern_id: 1,
						result: {
							title: 'Autumn Leaves Set',
							design_count: 6,
							format_count: 4,
							has_duplicate_files: false
						}
					})
				)
		});
		const store = new UploadStore(dependencies);

		const started = store.start([zip()]);
		expect(store.single?.phase).toBe('uploading');
		expect(store.single?.filename).toBe('Herbstblaetter_2026.zip');
		expect(store.single?.sentBytes).toBe(2 * MB);
		expect(store.single?.totalBytes).toBe(6 * MB);

		answer.resolve({ outcome: 'accepted', job: job() });
		await started;
		expect(store.single?.phase).toBe('processing');

		await vi.advanceTimersByTimeAsync(499);
		expect(dependencies.getJob).not.toHaveBeenCalled();
		await vi.advanceTimersByTimeAsync(1);
		expect(dependencies.getJob).toHaveBeenCalledTimes(1);
		expect(dependencies.getJob).toHaveBeenCalledWith('job-1');
		expect(store.single?.phase).toBe('processing');

		await vi.advanceTimersByTimeAsync(500);
		expect(dependencies.getJob).toHaveBeenCalledTimes(2);
		expect(store.single?.phase).toBe('ready');
		expect(store.single?.job?.result?.design_count).toBe(6);
		expect(dependencies.refreshLibrary).toHaveBeenCalledTimes(1);

		await vi.advanceTimersByTimeAsync(5000);
		expect(dependencies.getJob).toHaveBeenCalledTimes(2);
	});

	it('is ready to review while only the AI suggestions are still coming', async () => {
		const result = {
			title: 'Autumn Leaves Set',
			design_count: 6,
			format_count: 4,
			has_duplicate_files: false
		};
		const done = { detail: {}, state: 'done' } as const;
		const previewsDrawn = job({
			state: 'running',
			pattern_id: 1,
			steps: [
				{ key: 'uploading', ...done },
				{ key: 'unpacking', ...done },
				{ key: 'reading_designs', ...done },
				{ key: 'checking_duplicates', ...done },
				{ key: 'drawing_previews', ...done },
				{ key: 'ai_suggestions', state: 'active', detail: {} }
			]
		});
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const)),
			getJob: vi
				.fn<UploadDependencies['getJob']>()
				.mockResolvedValueOnce(previewsDrawn)
				.mockResolvedValueOnce({ ...previewsDrawn, result })
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);
		await vi.advanceTimersByTimeAsync(500);
		expect(store.single?.phase).toBe('processing');

		await vi.advanceTimersByTimeAsync(500);
		expect(store.single?.phase).toBe('ready');
		expect(store.single?.job?.result).toEqual(result);
		expect(dependencies.refreshLibrary).toHaveBeenCalledOnce();

		expect(store.single?.awaitsSuggestions).toBe(true);
		store.dismiss();
	});

	it('shows the existing pattern when the same ZIP was uploaded before', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.resolve(duplicateZip))
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);

		expect(store.single?.phase).toBe('duplicate');
		expect(store.single?.duplicate?.existing).toEqual([existingPattern]);
		expect(store.single?.patternId).toBe(existingPattern.id);
		expect(dependencies.refreshLibrary).not.toHaveBeenCalled();
	});

	it('reports the code of a failed job and refreshes the library', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const)),
			getJob: vi.fn(() =>
				Promise.resolve(
					job({ state: 'failed', error: { code: 'unsafe_path', params: { name: '../x' } } })
				)
			)
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);
		await vi.advanceTimersByTimeAsync(500);

		expect(store.single?.phase).toBe('failed');
		expect(store.single?.error).toEqual({ code: 'unsafe_path', params: { name: '../x' } });
		expect(dependencies.refreshLibrary).toHaveBeenCalledTimes(1);
	});

	it('dismisses a job she discarded herself without reporting a failure', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const)),
			getJob: vi.fn(() =>
				Promise.resolve(job({ state: 'failed', error: { code: 'discarded', params: {} } }))
			)
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);
		await vi.advanceTimersByTimeAsync(500);

		expect(store.items).toEqual([]);
		expect(toasts.items).toEqual([]);
		expect(dependencies.refreshLibrary).toHaveBeenCalledTimes(1);
	});

	it('reports a rejected upload with the code from the server', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.reject(new UploadFailure('upload_too_large', { max_mb: 1 })))
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);

		expect(store.single?.phase).toBe('failed');
		expect(store.single?.error).toEqual({ code: 'upload_too_large', params: { max_mb: 1 } });
	});

	it('dismisses an upload turned away for a sign-in and asks for the password', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.reject(new UploadFailure('sign_in_required', {})))
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);

		expect(store.items).toEqual([]);
		expect(toasts.items).toEqual([
			expect.objectContaining({ text: 'Enter the password to continue.', tone: 'danger' })
		]);
	});

	it('dismisses a processing upload whose polling needs a sign-in', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const)),
			getJob: vi.fn(() => Promise.reject(new UploadFailure('sign_in_required', {})))
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);
		await vi.advanceTimersByTimeAsync(500);

		expect(store.items).toEqual([]);
	});

	it('keeps polling after a request that did not reach the server', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const)),
			getJob: vi
				.fn<UploadDependencies['getJob']>()
				.mockRejectedValueOnce(new TypeError('Failed to fetch'))
				.mockResolvedValueOnce(job({ state: 'done', pattern_id: 1 }))
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);
		await vi.advanceTimersByTimeAsync(500);
		expect(store.single?.phase).toBe('processing');

		await vi.advanceTimersByTimeAsync(500);
		expect(store.single?.phase).toBe('ready');
	});

	it('adopts the running uploads in their order when the app starts', async () => {
		const running = job({ id: 'job-1', state: 'running', filename: 'Schulalphabet.zip' });
		const queued = job({ id: 'job-2', filename: 'Teekanne.zip' });
		const suggestions = job({ id: 'job-3', kind: 'ai_suggest' });
		const dependencies = fakeDependencies({
			listJobs: vi.fn(() => Promise.resolve([running, queued, suggestions])),
			getJob: vi.fn(() => Promise.resolve(running))
		});
		const store = new UploadStore(dependencies);

		await store.resume();

		expect(store.items.map(({ filename, phase }) => [filename, phase])).toEqual([
			['Schulalphabet.zip', 'processing'],
			['Teekanne.zip', 'processing']
		]);
		expect(store.sending).toBe(false);
		await vi.advanceTimersByTimeAsync(500);
		expect(dependencies.getJob).toHaveBeenCalledExactlyOnceWith('job-1');
		store.dismiss();
	});

	it('leaves an upload alone at start that only waits for AI suggestions', async () => {
		const awaitingSuggestions = jobAwaitingSuggestions({ id: 'job-2' });
		const dependencies = fakeDependencies({
			listJobs: vi.fn(() => Promise.resolve([awaitingSuggestions]))
		});
		const store = new UploadStore(dependencies);

		await store.resume();

		expect(store.items).toEqual([]);
		await vi.advanceTimersByTimeAsync(500);
		expect(dependencies.getJob).not.toHaveBeenCalled();
	});

	describe('while a ready pattern waits for its AI suggestions', () => {
		async function readyStore(...answers: (JobOut | Error)[]) {
			const getJob = vi.fn<UploadDependencies['getJob']>();
			getJob.mockResolvedValueOnce(jobAwaitingSuggestions());
			for (const answer of answers) {
				if (answer instanceof Error) getJob.mockRejectedValueOnce(answer);
				else getJob.mockResolvedValueOnce(answer);
			}
			const store = new UploadStore(
				fakeDependencies({
					uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const)),
					getJob
				})
			);
			await store.start([zip()]);
			await vi.advanceTimersByTimeAsync(500);
			expect(store.single?.phase).toBe('ready');
			expect(store.single?.awaitsSuggestions).toBe(true);
			return { store, getJob };
		}

		it('waits until they arrive', async () => {
			const { store, getJob } = await readyStore(
				jobAwaitingSuggestions(),
				jobAwaitingSuggestions({ state: 'done' })
			);

			await vi.advanceTimersByTimeAsync(500);
			expect(store.single?.awaitsSuggestions).toBe(true);
			await vi.advanceTimersByTimeAsync(500);

			expect(store.single?.phase).toBe('ready');
			expect(store.single?.awaitsSuggestions).toBe(false);
			await vi.advanceTimersByTimeAsync(2000);
			expect(getJob).toHaveBeenCalledTimes(3);
		});

		it('stays ready when the job fails or is gone', async () => {
			const failed = await readyStore(
				jobAwaitingSuggestions({ state: 'failed', error: { code: 'internal_error', params: {} } })
			);
			await vi.advanceTimersByTimeAsync(500);
			expect(failed.store.single?.phase).toBe('ready');
			expect(failed.store.single?.awaitsSuggestions).toBe(false);

			const gone = await readyStore(new UploadFailure('job_not_found', {}));
			await vi.advanceTimersByTimeAsync(500);
			expect(gone.store.single?.phase).toBe('ready');
			expect(gone.store.single?.awaitsSuggestions).toBe(false);
		});

		it('asks again after a lost connection', async () => {
			const { store } = await readyStore(
				new TypeError('Failed to fetch'),
				jobAwaitingSuggestions({ state: 'done' })
			);

			await vi.advanceTimersByTimeAsync(500);
			expect(store.single?.awaitsSuggestions).toBe(true);
			await vi.advanceTimersByTimeAsync(500);

			expect(store.single?.awaitsSuggestions).toBe(false);
		});

		it('closes when the pattern was discarded', async () => {
			const { store } = await readyStore(
				jobAwaitingSuggestions({ state: 'failed', error: { code: 'discarded', params: {} } })
			);

			await vi.advanceTimersByTimeAsync(500);

			expect(store.items).toEqual([]);
		});

		it('stops asking once dismissed', async () => {
			const { store, getJob } = await readyStore();

			store.dismiss();
			await vi.advanceTimersByTimeAsync(2000);

			expect(getJob).toHaveBeenCalledTimes(1);
		});
	});

	it('forgets a ready upload once its pattern is deleted', async () => {
		const ready = job({ state: 'done', pattern_id: 3 });
		const store = new UploadStore(
			fakeDependencies({ listJobs: vi.fn(() => Promise.resolve([ready])) })
		);
		await store.resume();
		expect(store.single?.phase).toBe('ready');

		store.forgetPattern(4);
		expect(store.single?.phase).toBe('ready');

		store.forgetPattern(3);
		expect(store.items).toEqual([]);
	});

	it('keeps the last time estimate while too few recent samples exist', () => {
		let report: (sent: number, total: number) => void = () => {};
		const store = new UploadStore(
			fakeDependencies({
				uploadZip: vi.fn<UploadDependencies['uploadZip']>((_file, onProgress) => {
					report = onProgress;
					return new Promise(() => {});
				})
			})
		);

		void store.start([zip('Herbstblaetter_2026.zip', 10 * MB)]);
		vi.advanceTimersByTime(1000);
		report(2 * MB, 10 * MB);
		expect(store.single?.secondsLeft).toBe(4);

		vi.advanceTimersByTime(5000);
		report(3 * MB, 10 * MB);
		expect(store.single?.secondsLeft).toBe(4);
		store.dismiss();
	});

	it('treats a finished job without a pattern as failed', async () => {
		const store = new UploadStore(
			fakeDependencies({
				uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const)),
				getJob: vi.fn(() => Promise.resolve(job({ state: 'done', pattern_id: null })))
			})
		);

		await store.start([zip()]);
		await vi.advanceTimersByTimeAsync(500);

		expect(store.single?.phase).toBe('failed');
		expect(store.single?.error).toEqual({ code: 'internal_error', params: {} });
	});

	it('keeps polling after an answer without an error code', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const)),
			getJob: vi
				.fn<UploadDependencies['getJob']>()
				.mockRejectedValueOnce(new Error('Polling the upload answered 502'))
				.mockResolvedValueOnce(job({ state: 'done', pattern_id: 1 }))
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);
		await vi.advanceTimersByTimeAsync(500);
		expect(store.single?.phase).toBe('processing');

		await vi.advanceTimersByTimeAsync(500);
		expect(store.single?.phase).toBe('ready');
	});

	it('stays idle when no job is running at app start', async () => {
		const store = new UploadStore(fakeDependencies());

		await store.resume();

		expect(store.items).toEqual([]);
	});

	it('aborts the upload when dismissed', () => {
		let signal: AbortSignal | undefined;
		const dependencies = fakeDependencies({
			uploadZip: vi.fn<UploadDependencies['uploadZip']>((_file, _onProgress, abortSignal) => {
				signal = abortSignal;
				return new Promise<UploadAnswer>(() => {});
			})
		});
		const store = new UploadStore(dependencies);

		void store.start([zip()]);
		store.dismiss();

		expect(signal?.aborted).toBe(true);
		expect(store.items).toEqual([]);
	});

	it('stops polling once dismissed', async () => {
		const dependencies = fakeDependencies({
			uploadZip: vi.fn(() => Promise.resolve({ outcome: 'accepted', job: job() } as const))
		});
		const store = new UploadStore(dependencies);

		await store.start([zip()]);
		store.dismiss();
		await vi.advanceTimersByTimeAsync(2000);

		expect(dependencies.getJob).not.toHaveBeenCalled();
		expect(store.items).toEqual([]);
	});

	describe('with several ZIPs', () => {
		function phases(store: UploadStore) {
			return store.items.map((item) => item.phase);
		}

		/** Accepts every ZIP as a job named after it, and lets the test finish those jobs. */
		function acceptingServer() {
			const finished = new Map<string, Partial<JobOut>>();
			const uploadZip = vi.fn<UploadDependencies['uploadZip']>((file) =>
				Promise.resolve({
					outcome: 'accepted',
					job: job({ id: file.name, filename: file.name })
				} as const)
			);
			const getJob = vi.fn<UploadDependencies['getJob']>((id) =>
				Promise.resolve(job({ id, filename: id, state: 'running', ...finished.get(id) }))
			);
			const store = new UploadStore(fakeDependencies({ uploadZip, getJob }));
			return { store, uploadZip, getJob, finished };
		}

		it('sends them one after another without waiting for the processing', async () => {
			const answers = new Map([
				['a.zip', deferred<UploadAnswer>()],
				['b.zip', deferred<UploadAnswer>()]
			]);
			const dependencies = fakeDependencies({
				uploadZip: vi.fn<UploadDependencies['uploadZip']>((file) => answers.get(file.name)!.promise)
			});
			const store = new UploadStore(dependencies);

			void store.start([zip('a.zip'), zip('b.zip')]);
			expect(phases(store)).toEqual(['uploading', 'waiting']);
			expect(store.single).toBeNull();
			expect(store.sending).toBe(true);
			expect(dependencies.uploadZip).toHaveBeenCalledTimes(1);

			answers.get('a.zip')!.resolve({ outcome: 'accepted', job: job({ id: 'a' }) });
			await vi.advanceTimersByTimeAsync(0);
			expect(phases(store)).toEqual(['processing', 'uploading']);

			answers.get('b.zip')!.resolve({ outcome: 'accepted', job: job({ id: 'b' }) });
			await vi.advanceTimersByTimeAsync(0);
			expect(phases(store)).toEqual(['processing', 'processing']);
			expect(store.sending).toBe(false);
			expect(store.busy).toBe(true);
			store.dismiss();
		});

		it('takes more ZIPs while others are on their way', async () => {
			const answer = deferred<UploadAnswer>();
			const dependencies = fakeDependencies({
				uploadZip: vi
					.fn<UploadDependencies['uploadZip']>(() => new Promise(() => {}))
					.mockReturnValueOnce(answer.promise)
			});
			const store = new UploadStore(dependencies);

			void store.start([zip('first.zip')]);
			await store.start([zip('second.zip')]);
			expect(phases(store)).toEqual(['uploading', 'waiting']);
			expect(dependencies.uploadZip).toHaveBeenCalledTimes(1);

			answer.resolve({ outcome: 'accepted', job: job() });
			await vi.advanceTimersByTimeAsync(0);
			expect(phases(store)).toEqual(['processing', 'uploading']);
			store.dismiss();
		});

		it('starts over with the next ZIPs once all are finished', async () => {
			const store = new UploadStore(fakeDependencies());
			await store.start([new File(['photo'], 'photo.jpg')]);

			void store.start([zip('next.zip')]);

			expect(store.items.map((item) => item.filename)).toEqual(['next.zip']);
			store.dismiss();
		});

		it('goes on after a duplicate, a refused file and a failed transfer', async () => {
			const { store, uploadZip, finished } = acceptingServer();
			uploadZip
				.mockResolvedValueOnce(duplicateZip)
				.mockRejectedValueOnce(new UploadFailure('connection_lost'));
			finished.set('last.zip', { state: 'done', pattern_id: 9 });

			await store.start([
				zip('same.zip'),
				new File(['photo'], 'photo.jpg'),
				zip('lost.zip'),
				zip('last.zip')
			]);
			await vi.advanceTimersByTimeAsync(500);

			expect(phases(store)).toEqual(['duplicate', 'failed', 'failed', 'ready']);
			expect(store.items.map((item) => item.error?.code)).toEqual([
				undefined,
				'not_a_zip',
				'connection_lost',
				undefined
			]);
			expect(store.newPatternCount).toBe(1);
			expect(store.busy).toBe(false);
		});

		it('asks only about the ZIP the server works on', async () => {
			const { store, getJob, finished } = acceptingServer();
			await store.start([zip('a.zip'), zip('b.zip'), zip('c.zip')]);

			await vi.advanceTimersByTimeAsync(500);
			expect(getJob.mock.calls).toEqual([['a.zip']]);

			finished.set('a.zip', { state: 'done', pattern_id: 1 });
			finished.set('b.zip', { state: 'done', pattern_id: 2 });
			getJob.mockClear();
			await vi.advanceTimersByTimeAsync(500);
			expect(getJob.mock.calls).toEqual([['a.zip'], ['b.zip'], ['c.zip']]);
			expect(phases(store)).toEqual(['ready', 'ready', 'processing']);
			store.dismiss();
		});

		it('waits for the AI suggestions of all of them', async () => {
			const { store, getJob, finished } = acceptingServer();
			const awaiting = (patternId: number) => {
				const { state, result, steps } = jobAwaitingSuggestions();
				return { state, result, steps, pattern_id: patternId };
			};
			finished.set('a.zip', awaiting(1)).set('b.zip', awaiting(2));
			await store.start([zip('a.zip'), zip('b.zip')]);
			await vi.advanceTimersByTimeAsync(500);
			expect(phases(store)).toEqual(['ready', 'ready']);
			expect(store.busy).toBe(false);

			finished.set('a.zip', { ...awaiting(1), state: 'done' });
			await vi.advanceTimersByTimeAsync(500);
			expect(store.items.map((item) => item.awaitsSuggestions)).toEqual([false, true]);

			finished.set('b.zip', { ...awaiting(2), state: 'done' });
			await vi.advanceTimersByTimeAsync(500);
			expect(store.items.map((item) => item.awaitsSuggestions)).toEqual([false, false]);
			getJob.mockClear();
			await vi.advanceTimersByTimeAsync(2000);
			expect(getJob).not.toHaveBeenCalled();
		});

		it('counts one new pattern when the same ZIP was picked twice', async () => {
			const { store, uploadZip, getJob } = acceptingServer();
			uploadZip.mockResolvedValue({ outcome: 'accepted', job: job() });
			getJob.mockResolvedValue(job({ state: 'done', pattern_id: 1 }));

			await store.start([zip('a.zip'), zip('a copy.zip')]);
			await vi.advanceTimersByTimeAsync(500);

			expect(phases(store)).toEqual(['ready', 'ready']);
			expect(store.newPatternCount).toBe(1);
		});

		it('drops only the ZIP whose pattern was deleted', async () => {
			const { store, finished } = acceptingServer();
			finished.set('a.zip', { state: 'done', pattern_id: 1 });
			finished.set('b.zip', { state: 'done', pattern_id: 2 });
			await store.start([zip('a.zip'), zip('b.zip')]);
			await vi.advanceTimersByTimeAsync(500);

			store.forgetPattern(1);

			expect(store.items.map((item) => item.filename)).toEqual(['b.zip']);
		});

		it('sends nothing more once a sign-in is needed', async () => {
			const { store, uploadZip } = acceptingServer();
			uploadZip.mockRejectedValueOnce(new UploadFailure('sign_in_required', {}));

			await store.start([zip('a.zip'), zip('b.zip')]);

			expect(store.items).toEqual([]);
			expect(uploadZip).toHaveBeenCalledTimes(1);
			expect(toasts.items).toHaveLength(1);
		});
	});
});

describe('estimateSecondsLeft', () => {
	it('divides what is left by the speed of the last three seconds', () => {
		const samples = [
			{ at: 0, sent: 0 },
			{ at: 1000, sent: 2 * MB },
			{ at: 2000, sent: 4 * MB }
		];

		expect(estimateSecondsLeft(samples, 10 * MB)).toBe(3);
	});

	it('ignores samples older than three seconds', () => {
		const samples = [
			{ at: 0, sent: 0 },
			{ at: 10_000, sent: 1 * MB },
			{ at: 11_000, sent: 3 * MB },
			{ at: 12_000, sent: 5 * MB }
		];

		expect(estimateSecondsLeft(samples, 11 * MB)).toBe(3);
	});

	it('has no estimate with fewer than two samples', () => {
		expect(estimateSecondsLeft([], 10 * MB)).toBeNull();
		expect(estimateSecondsLeft([{ at: 0, sent: 0 }], 10 * MB)).toBeNull();
	});
});
