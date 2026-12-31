import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { type PatternUpdate } from '#lib/api/editing.js';
import { ApiFailure } from '#lib/api/failure.js';
import type { PatternDetail } from '#lib/api/patterns.js';
import type { components } from '#lib/api/schema.js';
import { UploadFailure } from '#lib/api/upload.js';
import {
	createEditor,
	forgetHandedOverChangesUnlessFor,
	SUGGESTION_POLL_MS,
	TEXT_PAUSE_MS,
	type EditorClient
} from './editor.svelte.js';
import { toasts } from './toasts.svelte.js';

vi.mock('$app/navigation', () => ({
	goto: vi.fn(() => Promise.resolve()),
	invalidate: vi.fn(() => Promise.resolve())
}));

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

function file(id: number, name: string, format: string): FileOut {
	return {
		id,
		name,
		format,
		kind: 'embroidery',
		companion_ids: [],
		archive_name: null,
		is_preferred: format === 'EXP',
		is_added: false,
		can_rename: false,
		size_bytes: 42 * 1024,
		download_url: `/api/files/${id}/download`
	};
}

function design(id: number, name: string, files: FileOut[]): DesignOut {
	return {
		id,
		name,
		comment: '',
		pattern_title: '',
		width_mm: 94,
		height_mm: 98,
		stitch_count: 11204,
		color_count: 4,
		formats: files.map((entry) => entry.format ?? ''),
		missing_formats: [],
		duplicate_formats: [],
		needs_look: false,
		likely_match_design_id: null,
		instructions: [],
		image_id: null,
		thumb_url: null,
		files
	};
}

const oakFile = file(11, 'HB_eiche_100.exp', 'EXP');
const mapleFile = file(21, 'HB_ahorn_100.exp', 'EXP');

const autumnLeaves: PatternDetail = {
	id: 1,
	title: 'Autumn Leaves Set',
	status: 'to_review',
	category: null,
	tags: ['towel'],
	notes: '',
	cover: null,
	created_at: '2026-12-18T10:00:00Z',
	design_count: 2,
	file_count: 2,
	zip_file_count: 2,
	formats: ['EXP'],
	preferred_format: 'EXP',
	has_preferred_format: true,
	hoop_sizes: ['10x10'],
	match: null,
	zips: [
		{
			id: 1,
			name: 'Herbstblaetter_2026.zip',
			size_bytes: 5 * 1024 * 1024,
			other_pattern_count: 0,
			download_url: '/api/patterns/1/originals/1'
		}
	],
	motifs: [],
	designs_by_zip: [],
	asks_to_split: false,
	title_suggestion: {
		value: 'Autumn Leaves Set',
		source: 'pdf_heading',
		detail: 'Herbstblätter – Autumn Leaves Set'
	},
	images: [],
	hidden_photos: [],
	designs: [design(1, 'Oak leaf 10x10', [oakFile]), design(2, 'Maple leaf 10x10', [mapleFile])],
	instructions: [],
	other_files: [],
	needs_look_count: 0,
	duplicate_matches: [],
	downloads: [],
	ai: null
};

type JobOut = components['schemas']['JobOut'];

function aiJob(state: JobOut['state'] = 'queued', kind: JobOut['kind'] = 'ai_suggest'): JobOut {
	const finished = state === 'done' || state === 'failed';
	return {
		id: `${kind}-job`,
		kind,
		state,
		filename: null,
		size_bytes: null,
		steps: [{ key: 'ai_suggestions', state: finished ? 'done' : 'pending', detail: {} }],
		pattern_id: 1,
		result: null,
		error: null
	};
}

const withSuggestions: PatternDetail = {
	...autumnLeaves,
	ai: {
		status: 'ready',
		error_code: null,
		title: { value: 'Herbstblätter', state: 'pending' },
		category: { value: 'Seasons', state: 'pending' },
		tags: [{ value: 'leaf', state: 'pending' }]
	}
};

function deferred<T>() {
	let resolve!: (value: T) => void;
	let reject!: (reason: unknown) => void;
	const promise = new Promise<T>((done, fail) => {
		resolve = done;
		reject = fail;
	});
	return { promise, resolve, reject };
}

function fakeClient(overrides: Partial<EditorClient> = {}) {
	return {
		updatePattern: vi.fn<EditorClient['updatePattern']>((_, body) =>
			Promise.resolve({ ...autumnLeaves, ...body } as PatternDetail)
		),
		updateDesign: vi.fn<EditorClient['updateDesign']>(() => Promise.resolve(autumnLeaves)),
		moveFile: vi.fn<EditorClient['moveFile']>(() => Promise.resolve(autumnLeaves)),
		deleteFile: vi.fn<EditorClient['deleteFile']>(() => Promise.resolve(autumnLeaves)),
		renameFile: vi.fn<EditorClient['renameFile']>(() => Promise.resolve(autumnLeaves)),
		setPhotoHidden: vi.fn<EditorClient['setPhotoHidden']>(() => Promise.resolve(autumnLeaves)),
		addFile: vi.fn<EditorClient['addFile']>(() => Promise.resolve(autumnLeaves)),
		deletePattern: vi.fn<EditorClient['deletePattern']>(() => Promise.resolve()),
		splitPattern: vi.fn<EditorClient['splitPattern']>(() =>
			Promise.resolve({ patterns: [], remaining: null })
		),
		createCategory: vi.fn<EditorClient['createCategory']>((name) =>
			Promise.resolve({ id: 5, name, pattern_count: 0 })
		),
		refreshLibrary: vi.fn<EditorClient['refreshLibrary']>(() => Promise.resolve()),
		forgetUploadOf: vi.fn<EditorClient['forgetUploadOf']>(),
		getPattern: vi.fn<EditorClient['getPattern']>(() => Promise.resolve(autumnLeaves)),
		setSuggestionState: vi.fn<EditorClient['setSuggestionState']>(() =>
			Promise.resolve(autumnLeaves)
		),
		setTagSuggestionState: vi.fn<EditorClient['setTagSuggestionState']>(() =>
			Promise.resolve(autumnLeaves)
		),
		dismissTagSuggestions: vi.fn<EditorClient['dismissTagSuggestions']>(() =>
			Promise.resolve(autumnLeaves)
		),
		askForSuggestions: vi.fn<EditorClient['askForSuggestions']>(() => Promise.resolve(aiJob())),
		getJob: vi.fn<EditorClient['getJob']>(() => Promise.resolve(aiJob('done'))),
		listActiveJobs: vi.fn<EditorClient['listActiveJobs']>(() => Promise.resolve([])),
		...overrides
	};
}

const busy = new ApiFailure({ error: { code: 'pattern_busy', params: {} } }, 409);
const signInRequired = new ApiFailure({ error: { code: 'sign_in_required', params: {} } }, 401);

describe('editor store', () => {
	beforeEach(() => {
		vi.useFakeTimers();
	});

	afterEach(() => {
		toasts.clear();
		vi.useRealTimers();
	});

	it('sends one PATCH with the last title after a pause of 600 ms', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		editor.setTitle('Autumn');
		await vi.advanceTimersByTimeAsync(200);
		editor.setTitle('Autumn Leaves');
		await vi.advanceTimersByTimeAsync(200);
		editor.setTitle('Autumn Leaves Mini');
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS - 1);
		expect(client.updatePattern).not.toHaveBeenCalled();

		await vi.advanceTimersByTimeAsync(1);

		expect(client.updatePattern).toHaveBeenCalledExactlyOnceWith(1, {
			title: 'Autumn Leaves Mini'
		});
		expect(editor.pattern.title).toBe('Autumn Leaves Mini');
	});

	it('stores what she typed before it splits and keeps the rest of the set', async () => {
		const rest = { ...autumnLeaves, design_count: 1, designs: [autumnLeaves.designs[0]] };
		const client = fakeClient({
			splitPattern: vi.fn(() => Promise.resolve({ patterns: [], remaining: rest }))
		});
		const editor = createEditor(autumnLeaves, client);

		editor.setNotes('Use tear-away stabiliser.');
		const outcome = await editor.split([[2]], 'designs');

		expect(client.updatePattern).toHaveBeenCalledExactlyOnceWith(1, {
			notes: 'Use tear-away stabiliser.'
		});
		expect(client.splitPattern).toHaveBeenCalledExactlyOnceWith(1, [[2]], 'designs');
		expect(outcome).toEqual({ patterns: [], remaining: rest });
		expect(editor.pattern).toEqual(rest);
		expect(client.refreshLibrary).toHaveBeenCalledOnce();
		expect(client.forgetUploadOf).not.toHaveBeenCalled();
	});

	it('forgets the upload of a set that was split completely', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		await editor.split([[1], [2]], 'zips');

		expect(client.forgetUploadOf).toHaveBeenCalledExactlyOnceWith(1);
	});

	it('answers why a split failed instead of showing a toast behind the dialog', async () => {
		const client = fakeClient({ splitPattern: vi.fn(() => Promise.reject(busy)) });
		const editor = createEditor(autumnLeaves, client);

		expect(await editor.split([[1], [2]], 'zips')).toEqual({
			error: 'Wait until this pattern has finished processing.'
		});
		expect(toasts.items).toEqual([]);
	});

	it('does not split while a change could not be stored', async () => {
		const client = fakeClient({ updatePattern: vi.fn(() => Promise.reject(busy)) });
		const editor = createEditor(autumnLeaves, client);

		editor.setTitle('Autumn');

		expect(await editor.split([[1], [2]], 'zips')).toHaveProperty('error');
		expect(client.splitPattern).not.toHaveBeenCalled();
	});

	it('remembers that the motifs belong together', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		await editor.keepAsSet();

		expect(client.updatePattern).toHaveBeenCalledExactlyOnceWith(1, { kept_as_set: true });
	});

	it('sends what is pending at once on flush', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		editor.setNotes('Use tear-away stabiliser.');
		expect(editor.hasUnsavedChanges).toBe(true);
		const flushed = await editor.flush();

		expect(flushed).toBe(true);
		expect(client.updatePattern).toHaveBeenCalledExactlyOnceWith(1, {
			notes: 'Use tear-away stabiliser.'
		});
		expect(editor.hasUnsavedChanges).toBe(false);
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);
		expect(client.updatePattern).toHaveBeenCalledOnce();
	});

	it('sends a title at once when she leaves the field', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('title');
		editor.setTitle('Autumn');
		await editor.blurField('title');

		expect(client.updatePattern).toHaveBeenCalledExactlyOnceWith(1, { title: 'Autumn' });
	});

	it('keeps the typed value and reports a failed PATCH', async () => {
		const client = fakeClient({ updatePattern: vi.fn(() => Promise.reject(busy)) });
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('title');
		editor.setTitle('Autumn');
		const stored = await editor.blurField('title');

		expect(stored).toBe(false);
		expect(editor.title).toBe('Autumn');
		expect(editor.pattern.title).toBe('Autumn Leaves Set');
		expect(toasts.items).toEqual([
			expect.objectContaining({
				text: 'Wait until this pattern has finished processing.',
				tone: 'danger'
			})
		]);
		expect(editor.hasUnsavedChanges).toBe(true);
	});

	it('tells her she stays on the page when a flush fails', async () => {
		const client = fakeClient({ updatePattern: vi.fn(() => Promise.reject(busy)) });
		const editor = createEditor(autumnLeaves, client);

		editor.setTitle('Autumn');
		const flushed = await editor.flush();

		expect(flushed).toBe(false);
		expect(editor.title).toBe('Autumn');
		expect(toasts.items).toEqual([
			expect.objectContaining({
				text: 'Wait until this pattern has finished processing. Your change wasn’t saved, so you stay on this page.',
				tone: 'danger'
			})
		]);
	});

	it('asks for the password when a change is turned away for a sign-in', async () => {
		const client = fakeClient({ updatePattern: vi.fn(() => Promise.reject(signInRequired)) });
		const editor = createEditor(autumnLeaves, client);

		editor.setTitle('Autumn');
		const flushed = await editor.flush();

		expect(flushed).toBe(false);
		expect(editor.title).toBe('Autumn');
		expect(toasts.items).toEqual([
			expect.objectContaining({ text: 'Enter the password to continue.', tone: 'danger' })
		]);
		createEditor(autumnLeaves, fakeClient());
	});

	it('asks for the password once when several changes are turned away for a sign-in', async () => {
		const client = fakeClient({ updatePattern: vi.fn(() => Promise.reject(signInRequired)) });
		const editor = createEditor(autumnLeaves, client);

		editor.setTitle('Autumn');
		editor.setNotes('Linen');
		await editor.flush();

		expect(vi.mocked(client.updatePattern).mock.calls.length).toBeGreaterThan(1);
		expect(toasts.items.map((toast) => toast.text)).toEqual(['Enter the password to continue.']);
		createEditor(autumnLeaves, fakeClient());
	});

	it('hands what is not stored over to the editor she opens after signing in', async () => {
		const client = fakeClient({ updatePattern: vi.fn(() => Promise.reject(signInRequired)) });
		const editor = createEditor(autumnLeaves, client);
		editor.setTitle('Autumn');
		await editor.flush();
		editor.setNotes('Linen');
		editor.setTags(['towel', 'gift']);

		editor.handOverUnsavedChanges();
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);
		expect(client.updatePattern).toHaveBeenCalledTimes(2);

		const signedInClient = fakeClient();
		const resumed = createEditor(autumnLeaves, signedInClient);
		expect(resumed.title).toBe('Autumn');
		expect(resumed.notes).toBe('Linen');
		expect(resumed.tags).toEqual(['towel', 'gift']);
		await resumed.flush();

		expect(signedInClient.updatePattern).toHaveBeenCalledWith(1, { title: 'Autumn' });
		expect(signedInClient.updatePattern).toHaveBeenCalledWith(1, { notes: 'Linen' });
		expect(signedInClient.updatePattern).toHaveBeenCalledWith(1, { tags: ['towel', 'gift'] });
		expect(resumed.hasUnsavedChanges).toBe(false);
	});

	it('hands changes over once and only to the same pattern', () => {
		const editor = createEditor(autumnLeaves, fakeClient());
		editor.setTitle('Autumn');
		editor.handOverUnsavedChanges();

		const otherPattern = createEditor({ ...autumnLeaves, id: 2 }, fakeClient());
		const samePatternLater = createEditor(autumnLeaves, fakeClient());

		expect(otherPattern.title).toBe('Autumn Leaves Set');
		expect(samePatternLater.title).toBe('Autumn Leaves Set');
		expect(samePatternLater.hasUnsavedChanges).toBe(false);
	});

	it('brings handed-over changes back after the sign-in page was loaded again', async () => {
		const editor = createEditor(autumnLeaves, fakeClient());
		editor.setTitle('Autumn');
		editor.setTags(['towel']);
		editor.handOverUnsavedChanges();

		vi.resetModules();
		const reloaded = await import('./editor.svelte.js');
		const resumed = reloaded.createEditor(autumnLeaves, fakeClient());
		const openedAgain = reloaded.createEditor(autumnLeaves, fakeClient());

		expect(resumed.title).toBe('Autumn');
		expect(resumed.tags).toEqual(['towel']);
		expect(openedAgain.title).toBe('Autumn Leaves Set');
	});

	it('drops handed-over changes after ten minutes', async () => {
		const editor = createEditor(autumnLeaves, fakeClient());
		editor.setTitle('Autumn');
		editor.handOverUnsavedChanges();

		await vi.advanceTimersByTimeAsync(10 * 60 * 1000 + 1);

		expect(createEditor(autumnLeaves, fakeClient()).title).toBe('Autumn Leaves Set');
	});

	it('drops handed-over changes when signing in opens another page than their editor', () => {
		const editor = createEditor(autumnLeaves, fakeClient());
		editor.setTitle('Autumn');
		editor.handOverUnsavedChanges();

		forgetHandedOverChangesUnlessFor('/patterns/1/review?from=upload');
		forgetHandedOverChangesUnlessFor('/patterns/1/edit');
		expect(createEditor(autumnLeaves, fakeClient()).title).toBe('Autumn');

		editor.handOverUnsavedChanges();
		forgetHandedOverChangesUnlessFor('/patterns/2/review');
		expect(createEditor(autumnLeaves, fakeClient()).title).toBe('Autumn Leaves Set');

		editor.handOverUnsavedChanges();
		forgetHandedOverChangesUnlessFor('/');
		expect(createEditor(autumnLeaves, fakeClient()).title).toBe('Autumn Leaves Set');
	});

	it('does not send a field again while its request is still on the way', async () => {
		const answer = deferred<PatternDetail>();
		const client = fakeClient({ updatePattern: vi.fn(() => answer.promise) });
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('notes');
		editor.setNotes('Linen');
		const blurred = editor.blurField('notes');
		await Promise.resolve();
		const flushed = editor.flush();
		answer.reject(busy);

		expect(await flushed).toBe(false);
		await blurred;
		expect(client.updatePattern).toHaveBeenCalledOnce();
		expect(toasts.items).toHaveLength(1);
	});

	it('shows a cleared category before the answer arrives', async () => {
		const answer = deferred<PatternDetail>();
		const client = fakeClient({ updatePattern: vi.fn(() => answer.promise) });
		const editor = createEditor({ ...autumnLeaves, category: { id: 4, name: 'Seasons' } }, client);

		editor.setCategory(null);

		expect(editor.category).toBeNull();
		answer.resolve({ ...autumnLeaves, category: null });
		await editor.flush();
		expect(editor.category).toBeNull();
	});

	it('replaces the designs with the answer of a move', async () => {
		const moved: PatternDetail = {
			...autumnLeaves,
			designs: [design(2, 'Maple leaf 10x10', [mapleFile, oakFile])],
			design_count: 1
		};
		const client = fakeClient({ moveFile: vi.fn(() => Promise.resolve(moved)) });
		const editor = createEditor(autumnLeaves, client);

		const done = await editor.moveFile(11, 2);

		expect(done).toBe(true);
		expect(client.moveFile).toHaveBeenCalledExactlyOnceWith(11, 2);
		expect(editor.pattern.designs.map((entry) => entry.name)).toEqual(['Maple leaf 10x10']);
		expect(editor.pattern.designs[0].files.map((entry) => entry.id)).toEqual([21, 11]);
	});

	it('refreshes the library counts after a file was moved or deleted', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		await editor.moveFile(11, null);
		expect(client.refreshLibrary).toHaveBeenCalledOnce();

		await editor.deleteFile(11);
		expect(client.refreshLibrary).toHaveBeenCalledTimes(2);
	});

	it('tells while a file is being moved or deleted', async () => {
		const answer = deferred<PatternDetail>();
		const client = fakeClient({ deleteFile: vi.fn(() => answer.promise) });
		const editor = createEditor(autumnLeaves, client);

		const deleting = editor.deleteFile(11);
		expect(editor.changingFiles).toBe(true);

		answer.resolve(autumnLeaves);
		await deleting;
		expect(editor.changingFiles).toBe(false);
	});

	it('stops telling about a file change once it failed', async () => {
		const client = fakeClient({ moveFile: vi.fn(() => Promise.reject(busy)) });
		const editor = createEditor(autumnLeaves, client);

		await editor.moveFile(11, null);

		expect(editor.changingFiles).toBe(false);
	});

	it('leaves the library counts alone when a file could not be moved', async () => {
		const client = fakeClient({ moveFile: vi.fn(() => Promise.reject(busy)) });
		const editor = createEditor(autumnLeaves, client);

		expect(await editor.moveFile(11, null)).toBe(false);
		expect(client.refreshLibrary).not.toHaveBeenCalled();
	});

	it('says why a file keeps its name at its field instead of in a toast', async () => {
		const taken = new ApiFailure({ error: { code: 'file_name_taken', params: {} } }, 409);
		const client = fakeClient({ renameFile: vi.fn(() => Promise.reject(taken)) });
		const editor = createEditor(autumnLeaves, client);

		expect(await editor.renameFile(4, 'Leaves')).toEqual({
			error: 'Another file in this pattern already has this name.'
		});
		expect(toasts.items).toEqual([]);
		expect(editor.changingFiles).toBe(false);
	});

	it('forgets the picked cover when its photo is deleted', async () => {
		const client = fakeClient({ updatePattern: vi.fn(() => Promise.reject(busy)) });
		const editor = createEditor(autumnLeaves, client);
		editor.setCover(7);
		await vi.advanceTimersByTimeAsync(0);
		expect(editor.coverImageId).toBe(7);

		await editor.deleteFile(70);

		expect(editor.coverImageId).toBeNull();
	});

	const photo = (name: string) => new File(['pixels'], name);

	it('sends added photos one after the other and shows them as the server has them', async () => {
		const first = deferred<PatternDetail>();
		const addFile = vi.fn<EditorClient['addFile']>(() => Promise.resolve(autumnLeaves));
		addFile.mockReturnValueOnce(first.promise);
		const fresh = { ...autumnLeaves, file_count: 3 };
		const client = fakeClient({ addFile, getPattern: vi.fn(() => Promise.resolve(fresh)) });
		const editor = createEditor(autumnLeaves, client);

		editor.additions.add([photo('one.jpg'), photo('two.PNG')], 'photo');
		expect(editor.additions.uploadingPhotos).toHaveLength(2);
		expect(editor.hasUnsavedChanges).toBe(true);
		expect(addFile).toHaveBeenCalledOnce();
		addFile.mock.calls[0][2].onProgress(3, 6);
		expect(editor.additions.uploadingPhotos[0].fraction).toBe(0.5);

		first.resolve(autumnLeaves);
		expect(await editor.flush()).toBe(true);

		expect(addFile.mock.calls.map(([, { name }, { onlyPhotos }]) => [name, onlyPhotos])).toEqual([
			['one.jpg', true],
			['two.PNG', true]
		]);
		expect(editor.pattern.file_count).toBe(3);
		expect(editor.additions.running).toBe(false);
	});

	it('turns away files of the wrong type before it sends them', async () => {
		const client = fakeClient();
		const { additions } = createEditor(autumnLeaves, client);

		additions.add([photo('IMG_2047.heic')], 'photo');
		additions.add([photo('Herbst_Extra.zip')], 'file');
		await additions.settled();

		expect(client.addFile).not.toHaveBeenCalled();
		expect(additions.failedPhotos.map(({ error }) => error)).toEqual([
			'Use a JPG, PNG, WebP, GIF or BMP photo.'
		]);
		expect(additions.files.map(({ error }) => error)).toEqual([
			'Embroidery files and ZIPs can’t be added here. Upload them as a new pattern.'
		]);

		additions.dismiss(additions.failedPhotos[0].id);
		expect(additions.failedPhotos).toEqual([]);
	});

	it('stays on the page when a photo fails while she leaves', async () => {
		const failure = new UploadFailure('photo_unreadable');
		const client = fakeClient({ addFile: vi.fn(() => Promise.reject(failure)) });
		const editor = createEditor(autumnLeaves, client);

		editor.additions.add([photo('broken.jpg')], 'photo');

		expect(await editor.flush()).toBe(false);
		expect(editor.additions.failedPhotos[0].error).toBe('This photo could not be read.');
		expect(toasts.items[0].text).toContain('This photo could not be read.');
		expect(await editor.flush()).toBe(true);
	});

	it('stops adding files when she discards the pattern', async () => {
		const addFile = vi.fn<EditorClient['addFile']>(
			(_id, _file, { signal }) =>
				new Promise((_resolve, reject) =>
					signal?.addEventListener('abort', () => reject(new UploadFailure('connection_lost')))
				)
		);
		const editor = createEditor(autumnLeaves, fakeClient({ addFile }));
		editor.additions.add([photo('one.jpg'), photo('two.jpg')], 'photo');

		await editor.discard();
		await editor.additions.settled();

		expect(addFile).toHaveBeenCalledOnce();
		expect(editor.additions.failedPhotos).toEqual([]);
	});

	it('does not overwrite a title she is still typing with an answer', async () => {
		const answer = deferred<PatternDetail>();
		const client = fakeClient({ updatePattern: vi.fn(() => answer.promise) });
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('title');
		editor.setTitle('Autumn');
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);
		expect(client.updatePattern).toHaveBeenCalledOnce();
		editor.setTitle('Autumn Le');
		answer.resolve({ ...autumnLeaves, title: 'Autumn' });
		await vi.advanceTimersByTimeAsync(0);

		expect(editor.pattern.title).toBe('Autumn');
		expect(editor.title).toBe('Autumn Le');
	});

	it('keeps a title with focus while other answers arrive', async () => {
		const client = fakeClient({
			moveFile: vi.fn(() => Promise.resolve({ ...autumnLeaves, title: 'Server title' }))
		});
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('title');
		editor.setTitle('Autumn ');
		await editor.moveFile(11, null);

		expect(editor.title).toBe('Autumn ');
	});

	it('takes the stored title once she leaves the field', async () => {
		const client = fakeClient({
			updatePattern: vi.fn((_: number, body: PatternUpdate) =>
				Promise.resolve({ ...autumnLeaves, title: (body.title ?? '').trim() })
			)
		});
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('title');
		editor.setTitle('Autumn ');
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);
		expect(editor.title).toBe('Autumn ');

		await editor.blurField('title');

		expect(client.updatePattern).toHaveBeenCalledOnce();
		expect(editor.title).toBe('Autumn');
	});

	it('runs requests one after the other', async () => {
		const first = deferred<PatternDetail>();
		const client = fakeClient({ moveFile: vi.fn(() => first.promise) });
		const editor = createEditor(autumnLeaves, client);

		const moving = editor.moveFile(11, 2);
		editor.setTags(['towel', 'gift']);
		await vi.advanceTimersByTimeAsync(0);
		expect(client.updatePattern).not.toHaveBeenCalled();
		expect(editor.tags).toEqual(['towel', 'gift']);
		expect(editor.saving).toBe(true);

		first.resolve(autumnLeaves);
		await moving;
		await editor.flush();

		expect(client.updatePattern).toHaveBeenCalledExactlyOnceWith(1, { tags: ['towel', 'gift'] });
		expect(editor.saving).toBe(false);
	});

	it('creates a category and sets it on the pattern', async () => {
		const client = fakeClient({
			updatePattern: vi.fn(() =>
				Promise.resolve({ ...autumnLeaves, category: { id: 5, name: 'Christmas' } })
			)
		});
		const editor = createEditor(autumnLeaves, client);

		const category = await editor.createCategory('Christmas');
		await editor.flush();

		expect(category).toEqual({ id: 5, name: 'Christmas', pattern_count: 0 });
		expect(client.updatePattern).toHaveBeenCalledExactlyOnceWith(1, { category_id: 5 });
		expect(editor.category).toEqual({ id: 5, name: 'Christmas' });
	});

	it('renames a design after the pause', async () => {
		const client = fakeClient({
			updateDesign: vi.fn(() =>
				Promise.resolve({
					...autumnLeaves,
					designs: [design(1, 'Oak leaf small', [oakFile]), autumnLeaves.designs[1]]
				})
			)
		});
		const editor = createEditor(autumnLeaves, client);

		editor.renameDesign(1, 'Oak leaf small');
		expect(editor.designName(1)).toBe('Oak leaf small');
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);

		expect(client.updateDesign).toHaveBeenCalledExactlyOnceWith(1, { name: 'Oak leaf small' });
		expect(editor.pattern.designs[0].name).toBe('Oak leaf small');
	});

	it('keeps an empty title as a draft while she types and never sends it', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('title');
		editor.setTitle('');
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);

		expect(editor.title).toBe('');
		expect(editor.hasUnsavedChanges).toBe(false);
		expect(await editor.flush()).toBe(true);
		expect(client.updatePattern).not.toHaveBeenCalled();
		expect(toasts.items).toEqual([]);

		editor.setTitle('Autumn');
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);
		expect(client.updatePattern).toHaveBeenCalledExactlyOnceWith(1, { title: 'Autumn' });
	});

	it('goes back to the stored title when she leaves it empty', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('title');
		editor.setTitle('   ');
		await editor.blurField('title');

		expect(editor.title).toBe('Autumn Leaves Set');
		expect(client.updatePattern).not.toHaveBeenCalled();
	});

	it('goes back to the stored design name when she leaves it empty', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		editor.focusField('design-name:1');
		editor.renameDesign(1, '');
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);
		expect(editor.designName(1)).toBe('');
		await editor.blurField('design-name:1');

		expect(editor.designName(1)).toBe('Oak leaf 10x10');
		expect(editor.hasUnsavedChanges).toBe(false);
		expect(client.updateDesign).not.toHaveBeenCalled();
	});

	it('stores an empty design comment', async () => {
		const client = fakeClient();
		const editor = createEditor(
			{ ...autumnLeaves, designs: [{ ...autumnLeaves.designs[0], comment: 'Tear-away' }] },
			client
		);

		editor.setDesignComment(1, '');
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);

		expect(client.updateDesign).toHaveBeenCalledExactlyOnceWith(1, { comment: '' });
	});

	it('saves the pattern after sending what is pending and refreshes the library', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		editor.setTitle('Autumn');
		const saved = await editor.save();

		expect(saved).toBe(true);
		expect(vi.mocked(client.updatePattern).mock.calls).toEqual([
			[1, { title: 'Autumn' }],
			[1, { status: 'saved' }]
		]);
		expect(client.refreshLibrary).toHaveBeenCalledOnce();
		expect(client.forgetUploadOf).toHaveBeenCalledExactlyOnceWith(1);
	});

	it('does not save when a pending change fails', async () => {
		const client = fakeClient({ updatePattern: vi.fn(() => Promise.reject(busy)) });
		const editor = createEditor(autumnLeaves, client);

		editor.setTitle('Autumn');
		const saved = await editor.save();

		expect(saved).toBe(false);
		expect(client.updatePattern).toHaveBeenCalledOnce();
		expect(client.forgetUploadOf).not.toHaveBeenCalled();
		expect(client.refreshLibrary).not.toHaveBeenCalled();
	});

	it('discards the pattern without sending what is pending', async () => {
		const client = fakeClient();
		const editor = createEditor(autumnLeaves, client);

		editor.setTitle('Autumn');
		const discarded = await editor.discard();
		await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);

		expect(discarded).toBe(true);
		expect(client.deletePattern).toHaveBeenCalledExactlyOnceWith(1);
		expect(client.updatePattern).not.toHaveBeenCalled();
		expect(client.refreshLibrary).toHaveBeenCalledOnce();
		expect(client.forgetUploadOf).toHaveBeenCalledExactlyOnceWith(1);
	});

	it('reports a failed discard', async () => {
		const client = fakeClient({
			deletePattern: vi.fn(() => Promise.reject(new ApiFailure(undefined, null)))
		});
		const editor = createEditor(autumnLeaves, client);

		expect(await editor.discard()).toBe(false);
		expect(client.forgetUploadOf).not.toHaveBeenCalled();
		expect(toasts.items).toEqual([
			expect.objectContaining({ text: 'Something went wrong. Please try again.' })
		]);
	});

	describe('suggestions', () => {
		it('replaces a title she typed and has not stored with the accepted one', async () => {
			const accepted = { ...withSuggestions, title: 'Herbstblätter' };
			const client = fakeClient({ setSuggestionState: vi.fn(() => Promise.resolve(accepted)) });
			const editor = createEditor(withSuggestions, client);

			editor.setTitle('Autumn');
			expect(await editor.acceptTitle()).toBe(true);
			await vi.advanceTimersByTimeAsync(TEXT_PAUSE_MS);

			expect(client.setSuggestionState).toHaveBeenCalledExactlyOnceWith(1, 'title', 'accepted');
			expect(client.updatePattern).not.toHaveBeenCalled();
			expect(editor.title).toBe('Herbstblätter');
		});

		it('undoes and dismisses through the suggestion state', async () => {
			const client = fakeClient();
			const editor = createEditor(withSuggestions, client);

			await editor.undoTitle();
			await editor.dismissCategory();
			await editor.acceptTag('leaf');
			await editor.dismissTag('leaf');
			await editor.dismissAllTags();

			expect(vi.mocked(client.setSuggestionState).mock.calls).toEqual([
				[1, 'title', 'pending'],
				[1, 'category', 'dismissed']
			]);
			expect(vi.mocked(client.setTagSuggestionState).mock.calls).toEqual([
				[1, 'leaf', 'accepted'],
				[1, 'leaf', 'dismissed']
			]);
			expect(client.dismissTagSuggestions).toHaveBeenCalledExactlyOnceWith(1);
		});

		it('replaces a category she picked and has not stored with the accepted one', async () => {
			const seasons = { id: 7, name: 'Seasons' };
			const client = fakeClient({
				setSuggestionState: vi.fn(() => Promise.resolve({ ...withSuggestions, category: seasons }))
			});
			const editor = createEditor(withSuggestions, client);

			editor.setCategory({ id: 3, name: 'Animals' });
			await editor.acceptCategory();

			expect(client.setSuggestionState).toHaveBeenCalledExactlyOnceWith(1, 'category', 'accepted');
			expect(client.updatePattern).not.toHaveBeenCalled();
			expect(editor.category).toEqual(seasons);
		});

		it('offers to take back only what she accepted in this editor', async () => {
			const acceptedBefore: PatternDetail = {
				...withSuggestions,
				ai: { ...withSuggestions.ai!, category: { value: 'Seasons', state: 'accepted' } }
			};
			const titleAccepted: PatternDetail = {
				...acceptedBefore,
				ai: { ...acceptedBefore.ai!, title: { value: 'Herbstblätter', state: 'accepted' } }
			};
			const client = fakeClient({
				setSuggestionState: vi
					.fn<EditorClient['setSuggestionState']>()
					.mockResolvedValueOnce(titleAccepted)
					.mockResolvedValueOnce(acceptedBefore)
			});
			const editor = createEditor(acceptedBefore, client);
			expect(editor.acceptedHere('category')).toBe(false);
			expect(editor.acceptedHere('title')).toBe(false);

			await editor.acceptTitle();
			expect(editor.acceptedHere('title')).toBe(true);

			await editor.undoTitle();
			expect(editor.acceptedHere('title')).toBe(false);
			expect(editor.acceptedHere('category')).toBe(false);
		});

		it('does not count an accept that failed', async () => {
			const client = fakeClient({ setSuggestionState: vi.fn(() => Promise.reject(busy)) });
			const editor = createEditor(withSuggestions, client);

			await editor.acceptTitle();

			expect(editor.acceptedHere('title')).toBe(false);
		});

		it('loads the pattern once more when the suggestions may have arrived before the page', async () => {
			const client = fakeClient({ getPattern: vi.fn(() => Promise.resolve(withSuggestions)) });
			const editor = createEditor(autumnLeaves, client);

			const stop = editor.watchSuggestions(true);
			await vi.advanceTimersByTimeAsync(0);

			expect(client.getPattern).toHaveBeenCalledExactlyOnceWith(1);
			expect(editor.pattern.ai).toEqual(withSuggestions.ai);
			stop();
		});

		it('does not load the pattern again without AI or with suggestions on screen', async () => {
			for (const [pattern, aiEnabled] of [
				[autumnLeaves, false],
				[withSuggestions, true]
			] as const) {
				const client = fakeClient();
				const editor = createEditor(pattern, client);

				const stop = editor.watchSuggestions(aiEnabled);
				await vi.advanceTimersByTimeAsync(0);

				expect(client.getPattern).not.toHaveBeenCalled();
				stop();
			}
		});

		it('reports a suggestion that is gone', async () => {
			const gone = new ApiFailure({ error: { code: 'suggestion_not_found', params: {} } }, 404);
			const client = fakeClient({ setSuggestionState: vi.fn(() => Promise.reject(gone)) });
			const editor = createEditor(withSuggestions, client);

			expect(await editor.acceptTitle()).toBe(false);
			expect(toasts.items).toEqual([
				expect.objectContaining({
					text: 'This suggestion is no longer available. Reload the page.'
				})
			]);
		});

		it('waits for the AI step of the upload and keeps her edits when the suggestions arrive', async () => {
			const running = { ...aiJob('running', 'ingest'), id: 'upload' };
			running.steps = [
				{ key: 'drawing_previews', state: 'done', detail: {} },
				{ key: 'ai_suggestions', state: 'active', detail: {} }
			];
			const client = fakeClient({
				listActiveJobs: vi
					.fn<EditorClient['listActiveJobs']>()
					.mockResolvedValueOnce([{ ...running, pattern_id: 2 }, running])
					.mockResolvedValue([]),
				getJob: vi
					.fn<EditorClient['getJob']>()
					.mockResolvedValueOnce(running)
					.mockResolvedValueOnce({ ...running, state: 'done', steps: [] }),
				getPattern: vi.fn(() => Promise.resolve(withSuggestions))
			});
			const editor = createEditor(autumnLeaves, client);

			const stop = editor.watchSuggestions(false);
			await vi.advanceTimersByTimeAsync(0);
			expect(editor.suggestionsComing).toBe(true);
			editor.focusField('notes');
			editor.setNotes('Tear-away');
			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS);
			expect(editor.suggestionsComing).toBe(true);
			expect(client.getPattern).not.toHaveBeenCalled();

			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS);

			expect(vi.mocked(client.getJob).mock.calls).toEqual([['upload'], ['upload']]);
			expect(editor.suggestionsComing).toBe(false);
			expect(client.getPattern).toHaveBeenCalledExactlyOnceWith(1);
			expect(editor.pattern.ai).toEqual(withSuggestions.ai);
			expect(editor.notes).toBe('Tear-away');
			stop();
		});

		it('follows the request the upload handed on until its suggestions arrive', async () => {
			const upload = { ...aiJob('running', 'ingest'), id: 'upload' };
			upload.steps = [
				{ key: 'drawing_previews', state: 'active', detail: {} },
				{ key: 'ai_suggestions', state: 'pending', detail: {} }
			];
			const handedOn = aiJob('running');
			const client = fakeClient({
				listActiveJobs: vi
					.fn<EditorClient['listActiveJobs']>()
					.mockResolvedValueOnce([upload])
					.mockResolvedValueOnce([handedOn])
					.mockResolvedValue([]),
				getJob: vi
					.fn<EditorClient['getJob']>()
					.mockResolvedValueOnce({
						...upload,
						state: 'done',
						steps: upload.steps.map((step) => ({ ...step, state: 'done' }))
					})
					.mockResolvedValueOnce(aiJob('done')),
				getPattern: vi.fn(() => Promise.resolve(withSuggestions))
			});
			const editor = createEditor(autumnLeaves, client);

			const stop = editor.watchSuggestions(true);
			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS);
			expect(editor.suggestionsComing).toBe(true);
			expect(client.getPattern).not.toHaveBeenCalled();

			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS);

			expect(vi.mocked(client.getJob).mock.calls).toEqual([['upload'], ['ai_suggest-job']]);
			expect(editor.suggestionsComing).toBe(false);
			expect(client.getPattern).toHaveBeenCalledExactlyOnceWith(1);
			expect(editor.pattern.ai).toEqual(withSuggestions.ai);
			stop();
		});

		it('tries again when the request for the handed-on job is lost', async () => {
			const upload = { ...aiJob('running', 'ingest'), id: 'upload' };
			upload.steps = [
				{ key: 'drawing_previews', state: 'active', detail: {} },
				{ key: 'ai_suggestions', state: 'pending', detail: {} }
			];
			const client = fakeClient({
				listActiveJobs: vi
					.fn<EditorClient['listActiveJobs']>()
					.mockResolvedValueOnce([upload])
					.mockRejectedValueOnce(new ApiFailure(undefined, null))
					.mockResolvedValueOnce([aiJob('running')])
					.mockResolvedValue([]),
				getJob: vi
					.fn<EditorClient['getJob']>()
					.mockResolvedValueOnce({
						...upload,
						state: 'done',
						steps: upload.steps.map((step) => ({ ...step, state: 'done' }))
					})
					.mockResolvedValueOnce(aiJob('done')),
				getPattern: vi.fn(() => Promise.resolve(withSuggestions))
			});
			const editor = createEditor(autumnLeaves, client);

			const stop = editor.watchSuggestions(true);
			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS);
			expect(editor.suggestionsComing).toBe(true);
			expect(client.getPattern).not.toHaveBeenCalled();

			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS);
			expect(editor.suggestionsComing).toBe(true);

			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS);
			expect(editor.suggestionsComing).toBe(false);
			expect(client.getPattern).toHaveBeenCalledExactlyOnceWith(1);
			stop();
		});

		it('asks again and loads the new suggestions once the job ends', async () => {
			const client = fakeClient({ getPattern: vi.fn(() => Promise.resolve(withSuggestions)) });
			const editor = createEditor(autumnLeaves, client);
			const stop = editor.watchSuggestions(false);

			expect(await editor.askAgain()).toBe(true);
			expect(editor.suggestionsComing).toBe(true);
			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS);

			expect(client.askForSuggestions).toHaveBeenCalledExactlyOnceWith(1);
			expect(client.getJob).toHaveBeenCalledExactlyOnceWith('ai_suggest-job');
			expect(editor.suggestionsComing).toBe(false);
			expect(editor.pattern.ai).toEqual(withSuggestions.ai);
			stop();
		});

		it('stops waiting once the page is gone', async () => {
			const client = fakeClient();
			const editor = createEditor(autumnLeaves, client);
			const stop = editor.watchSuggestions(false);

			await editor.askAgain();
			stop();
			await vi.advanceTimersByTimeAsync(SUGGESTION_POLL_MS * 2);

			expect(client.getJob).not.toHaveBeenCalled();
			expect(editor.suggestionsComing).toBe(false);
		});

		it('says when AI is not set up', async () => {
			const notConfigured = new ApiFailure(
				{ error: { code: 'ai_not_configured', params: {} } },
				409
			);
			const client = fakeClient({ askForSuggestions: vi.fn(() => Promise.reject(notConfigured)) });
			const editor = createEditor(autumnLeaves, client);

			expect(await editor.askAgain()).toBe(false);
			expect(editor.suggestionsComing).toBe(false);
			expect(toasts.items).toEqual([
				expect.objectContaining({ text: 'Set up an AI service in the settings first.' })
			]);
		});
	});
});
