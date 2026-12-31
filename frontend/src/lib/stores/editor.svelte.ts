import { SvelteMap, SvelteSet } from 'svelte/reactivity';
import * as editing from '#lib/api/editing.js';
import {
	type CategoryOut,
	type CategoryRef,
	type DesignUpdate,
	type PatternUpdate
} from '#lib/api/editing.js';
import { errorMessage } from '#lib/api/errors.js';
import { ApiFailure, isSignInRequired } from '#lib/api/failure.js';
import { getPatternDetail, type PatternDetail } from '#lib/api/patterns.js';
import { refreshLibrary } from '#lib/api/refresh-library.js';
import { type NamedAfter, splitPattern, type SplitResult } from '#lib/api/sets.js';
import * as suggestions from '#lib/api/suggestions.js';
import { addPatternFile, type PatternFileOptions } from '#lib/api/upload.js';
import {
	type JobOut,
	type SuggestionField,
	type SuggestionState,
	willAskForSuggestions
} from '#lib/api/suggestions.js';
import { t } from '#lib/i18n/index.svelte.js';
import { type Addition, PatternAdditions } from '#lib/stores/pattern-additions.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import { upload } from '#lib/stores/upload.svelte.js';

export type EditorClient = {
	updatePattern: (patternId: number, body: PatternUpdate) => Promise<PatternDetail>;
	updateDesign: (designId: number, body: DesignUpdate) => Promise<PatternDetail>;
	moveFile: (fileId: number, designId: number | null) => Promise<PatternDetail>;
	deleteFile: (fileId: number) => Promise<PatternDetail>;
	renameFile: (fileId: number, stem: string) => Promise<PatternDetail>;
	setPhotoHidden: (imageId: number, isHidden: boolean) => Promise<PatternDetail>;
	addFile: (patternId: number, file: File, options: PatternFileOptions) => Promise<PatternDetail>;
	deletePattern: (patternId: number) => Promise<void>;
	splitPattern: (
		patternId: number,
		groups: number[][],
		namedAfter: NamedAfter
	) => Promise<SplitResult>;
	createCategory: (name: string) => Promise<CategoryOut>;
	refreshLibrary: () => Promise<unknown>;
	forgetUploadOf: (patternId: number) => void;
	getPattern: (patternId: number) => Promise<PatternDetail | null>;
	setSuggestionState: (
		patternId: number,
		field: SuggestionField,
		state: SuggestionState
	) => Promise<PatternDetail>;
	setTagSuggestionState: (
		patternId: number,
		tag: string,
		state: SuggestionState
	) => Promise<PatternDetail>;
	dismissTagSuggestions: (patternId: number) => Promise<PatternDetail>;
	askForSuggestions: (patternId: number) => Promise<JobOut>;
	getJob: (jobId: string) => Promise<JobOut>;
	listActiveJobs: () => Promise<JobOut[]>;
};

/** What a split made, or why it did not happen. */
export type SplitOutcome = SplitResult | { error: string };

export const TEXT_PAUSE_MS = 600;
/** How often a page waiting for AI suggestions asks whether they have arrived. */
export const SUGGESTION_POLL_MS = 1000;

export type TextField = 'title' | 'notes' | `design-name:${number}` | `design-comment:${number}`;
type ChoiceField = 'category' | 'tags' | 'cover';
type Field = TextField | ChoiceField;

type FieldValues = {
	title: string;
	notes: string;
	category: CategoryRef | null;
	tags: string[];
	cover: number | null;
};

type DraftValue = FieldValues[keyof FieldValues];
type Drafts = Partial<Record<Field, DraftValue>>;

type HandedOver = { patternId: number; drafts: Drafts; handedOverAt: number };

/**
 * Changes she made before her session ended, waiting for the editor she opens after signing in.
 * The tab's session storage keeps them while the sign-in page is loaded again; without one they
 * wait in memory. Changes older than `HANDED_OVER_MAX_AGE_MS` no longer belong to what she does.
 */
let handedOver: HandedOver | null = null;
const HANDED_OVER_KEY = 'hoopshelf.handedOverChanges';
const HANDED_OVER_MAX_AGE_MS = 10 * 60 * 1000;
const EDITOR_PATH = /\/patterns\/(\d+)\/(?:review|edit)\/?$/;

function handOver(changes: HandedOver): void {
	try {
		sessionStorage.setItem(HANDED_OVER_KEY, JSON.stringify(changes));
		handedOver = null;
	} catch {
		handedOver = changes;
	}
}

function readHandedOver(): HandedOver | null {
	try {
		const text = sessionStorage.getItem(HANDED_OVER_KEY);
		return text ? (JSON.parse(text) as HandedOver) : handedOver;
	} catch {
		return handedOver;
	}
}

function forgetHandedOver(): void {
	handedOver = null;
	try {
		sessionStorage.removeItem(HANDED_OVER_KEY);
	} catch {
		// Nothing was stored there.
	}
}

function takeHandedOver(): HandedOver | null {
	const changes = readHandedOver();
	forgetHandedOver();
	const fresh = changes && Date.now() - changes.handedOverAt <= HANDED_OVER_MAX_AGE_MS;
	return fresh ? changes : null;
}

/**
 * Signing in opens `destination`: changes handed over for another page than their pattern's
 * editor would otherwise turn up the next time she opens that editor.
 */
export function forgetHandedOverChangesUnlessFor(destination: string): void {
	const changes = readHandedOver();
	if (!changes) return;
	const [pathname] = destination.split(/[?#]/);
	const editorOf = EDITOR_PATH.exec(pathname)?.[1];
	if (Number(editorOf) !== changes.patternId) forgetHandedOver();
}

const defaultClient: EditorClient = {
	updatePattern: editing.updatePattern,
	updateDesign: editing.updateDesign,
	moveFile: editing.moveFile,
	deleteFile: editing.deleteFile,
	renameFile: editing.renameFile,
	setPhotoHidden: editing.setPhotoHidden,
	addFile: addPatternFile,
	deletePattern: editing.deletePattern,
	splitPattern,
	createCategory: editing.createCategory,
	refreshLibrary,
	forgetUploadOf: (patternId) => upload.forgetPattern(patternId),
	getPattern: (patternId) => getPatternDetail(fetch, patternId),
	setSuggestionState: suggestions.setSuggestionState,
	setTagSuggestionState: suggestions.setTagSuggestionState,
	dismissTagSuggestions: suggestions.dismissTagSuggestions,
	askForSuggestions: suggestions.askForSuggestions,
	getJob: suggestions.getJob,
	listActiveJobs: suggestions.listActiveJobs
};

function sameValue(a: unknown, b: unknown): boolean {
	return JSON.stringify(a) === JSON.stringify(b);
}

function designField(field: Field): { designId: number; key: 'name' | 'comment' } | null {
	const match = /^design-(name|comment):(\d+)$/.exec(field);
	return match ? { key: match[1] as 'name' | 'comment', designId: Number(match[2]) } : null;
}

/** A title or a design name she has emptied: the server needs one, so it is never sent. */
function isMissingName(field: Field, value: DraftValue | undefined): boolean {
	const named = field === 'title' || designField(field)?.key === 'name';
	return named && typeof value === 'string' && value.trim() === '';
}

function isTextField(field: Field): field is TextField {
	return field === 'title' || field === 'notes' || designField(field) !== null;
}

function failureText(error: unknown): string {
	return error instanceof ApiFailure ? errorMessage(error.body) : t('error.unknown');
}

/**
 * Keeps a pattern on the review page in step with the server (D-36). Every edit is stored at
 * once: text after a pause of 600 ms or on blur, everything else right away. Requests run one
 * after the other, and each answer replaces `pattern`. What she has typed and not yet seen
 * stored stays on screen, also when a request fails.
 */
export class Editor {
	pattern = $state() as PatternDetail;
	/** The photos and files on their way to the pattern, next to the edits of its fields. */
	readonly additions = new PatternAdditions((addition, signal) =>
		this.#sendAddition(addition, signal)
	);

	#client: EditorClient;
	#drafts = $state<Drafts>({});
	#accepted: Drafts = {};
	#inFlight = $state(0);
	#fileChanges = $state(0);
	#focused = new SvelteSet<Field>();
	#timers = new SvelteMap<Field, ReturnType<typeof setTimeout>>();
	#queuedFields = new SvelteSet<Field>();
	#sendingFields = new SvelteSet<Field>();
	#queue: Promise<void> = Promise.resolve();
	#failures = 0;
	#lastFailure = '';
	#splitting = false;
	#flushing = 0;
	#suggestionJob = $state<string | null>(null);
	#suggestionTimer: ReturnType<typeof setTimeout> | undefined;
	#acceptedHere = new SvelteSet<SuggestionField>();
	#closed = false;

	constructor(detail: PatternDetail, client: EditorClient = defaultClient) {
		this.pattern = detail;
		this.#client = client;
	}

	get saving(): boolean {
		return this.#inFlight > 0;
	}

	/** A file or photo is being changed; the lists show it as they were until the answer. */
	get changingFiles(): boolean {
		return this.#fileChanges > 0;
	}

	get hasUnsavedChanges(): boolean {
		return this.#inFlight > 0 || this.#unsentFields().length > 0 || this.additions.running;
	}

	get title(): string {
		return this.#value('title');
	}

	get notes(): string {
		return this.#value('notes');
	}

	get category(): CategoryRef | null {
		return this.#value('category');
	}

	get tags(): string[] {
		return this.#value('tags');
	}

	get coverImageId(): number | null {
		return this.#value('cover');
	}

	/** Whether she accepted this suggestion in this editor, so she may still take it back. */
	acceptedHere(field: SuggestionField): boolean {
		return this.#acceptedHere.has(field);
	}

	/** Whether the AI service is still working on suggestions for this pattern. */
	get suggestionsComing(): boolean {
		return this.#suggestionJob !== null;
	}

	designName(designId: number): string {
		return this.#designValue(`design-name:${designId}`);
	}

	designComment(designId: number): string {
		return this.#designValue(`design-comment:${designId}`);
	}

	setTitle(title: string): void {
		this.#type('title', title);
	}

	setNotes(notes: string): void {
		this.#type('notes', notes);
	}

	renameDesign(designId: number, name: string): void {
		this.#type(`design-name:${designId}`, name);
	}

	setDesignComment(designId: number, comment: string): void {
		this.#type(`design-comment:${designId}`, comment);
	}

	setCategory(category: CategoryRef | null): void {
		this.#choose('category', category);
	}

	setTags(tags: string[]): void {
		this.#choose('tags', tags);
	}

	setCover(imageId: number): void {
		this.#choose('cover', imageId);
	}

	async createCategory(name: string): Promise<CategoryOut | null> {
		try {
			const category = await this.#client.createCategory(name);
			this.setCategory({ id: category.id, name: category.name });
			return category;
		} catch (error) {
			this.#report(error);
			return null;
		}
	}

	focusField(field: TextField): void {
		this.#focused.add(field);
	}

	/** She left the field: what she typed is sent at once, and a name she emptied comes back. */
	blurField(field: TextField): Promise<boolean> {
		this.#focused.delete(field);
		if (isMissingName(field, this.#drafts[field])) {
			delete this.#drafts[field];
			delete this.#accepted[field];
			return Promise.resolve(true);
		}
		return this.#trackFailures(() => this.#send(field));
	}

	moveFile(fileId: number, designId: number | null): Promise<boolean> {
		return this.#changeFiles(() => this.#client.moveFile(fileId, designId));
	}

	deleteFile(fileId: number): Promise<boolean> {
		return this.#changeFiles(() => this.#client.deleteFile(fileId));
	}

	/** Answers why the file keeps its name, which stands at the field she typed the new one in. */
	async renameFile(fileId: number, stem: string): Promise<{ error: string } | null> {
		let failure: unknown = null;
		await this.#changeFiles(() =>
			this.#client.renameFile(fileId, stem).catch((error: unknown) => {
				failure = error;
				return null;
			})
		);
		return failure === null ? null : { error: failureText(failure) };
	}

	setPhotoHidden(imageId: number, isHidden: boolean): Promise<boolean> {
		return this.#changeFiles(() => this.#client.setPhotoHidden(imageId, isHidden));
	}

	/** The suggested title replaces the title, also one she has typed and not yet stored. */
	acceptTitle(): Promise<boolean> {
		this.#forgetDraft('title');
		return this.#changeSuggestion('title', 'accepted');
	}

	dismissTitle(): Promise<boolean> {
		return this.#changeSuggestion('title', 'dismissed');
	}

	/** Brings back the title from before, unless she has changed it since. */
	undoTitle(): Promise<boolean> {
		return this.#changeSuggestion('title', 'pending');
	}

	acceptCategory(): Promise<boolean> {
		this.#forgetDraft('category');
		return this.#changeSuggestion('category', 'accepted');
	}

	dismissCategory(): Promise<boolean> {
		return this.#changeSuggestion('category', 'dismissed');
	}

	undoCategory(): Promise<boolean> {
		return this.#changeSuggestion('category', 'pending');
	}

	acceptTag(tag: string): Promise<boolean> {
		return this.#storeSuggestion(() =>
			this.#client.setTagSuggestionState(this.pattern.id, tag, 'accepted')
		);
	}

	dismissTag(tag: string): Promise<boolean> {
		return this.#storeSuggestion(() =>
			this.#client.setTagSuggestionState(this.pattern.id, tag, 'dismissed')
		);
	}

	dismissAllTags(): Promise<boolean> {
		return this.#storeSuggestion(() => this.#client.dismissTagSuggestions(this.pattern.id));
	}

	/** Asks the AI service again; what it suggests replaces the suggestions still pending. */
	async askAgain(): Promise<boolean> {
		if (this.suggestionsComing) return true;
		let job: JobOut;
		try {
			job = await this.#client.askForSuggestions(this.pattern.id);
		} catch (error) {
			this.#report(error);
			return false;
		}
		this.#followSuggestions(job);
		return true;
	}

	/**
	 * Picks up a request to the AI service that still runs for this pattern, such as the one of
	 * its upload, and loads the suggestions once it ends. Answers a function that stops it.
	 * With AI on, suggestions that arrived after the page was loaded are loaded too.
	 */
	watchSuggestions(aiEnabled: boolean): () => void {
		this.#closed = false;
		void this.#client
			.listActiveJobs()
			.then((jobs) => {
				const job = this.#suggestionJobAmong(jobs);
				if (this.suggestionsComing) return;
				if (job) this.#followSuggestions(job);
				else if (aiEnabled && this.pattern.ai === null) void this.#reload();
			})
			.catch(() => undefined);
		return () => {
			this.#closed = true;
			clearTimeout(this.#suggestionTimer);
			this.#suggestionJob = null;
		};
	}

	/**
	 * Sends every change that is still waiting and resolves once all requests are answered. She
	 * flushes to leave the page, so a failure tells her that she stays because it was not stored.
	 */
	async flush(): Promise<boolean> {
		this.#flushing += 1;
		try {
			return await this.#trackFailures(async () => {
				const additions = this.additions.running ? this.additions.settled() : null;
				await this.#storeFields();
				if (!additions) return;
				const failure = await additions;
				if (failure !== null) this.#reportText(failure);
				await this.#storeFields();
			});
		} finally {
			this.#flushing -= 1;
		}
	}

	async save(): Promise<boolean> {
		if (!(await this.flush())) return false;
		const saved = await this.#trackFailures(() =>
			this.#enqueue(async () =>
				this.#accept(await this.#client.updatePattern(this.pattern.id, { status: 'saved' }))
			)
		);
		if (saved) {
			this.#client.forgetUploadOf(this.pattern.id);
			void this.#client.refreshLibrary().catch(() => undefined);
		}
		return saved;
	}

	async discard(): Promise<boolean> {
		for (const timer of this.#timers.values()) clearTimeout(timer);
		this.#timers.clear();
		this.#drafts = {};
		this.#accepted = {};
		this.additions.cancel();
		await this.#settled();
		try {
			await this.#client.deletePattern(this.pattern.id);
		} catch (error) {
			this.#report(error);
			return false;
		}
		this.#client.forgetUploadOf(this.pattern.id);
		void this.#client.refreshLibrary().catch(() => undefined);
		return true;
	}

	/** She answered that the motifs of the ZIP belong together. */
	keepAsSet(): Promise<boolean> {
		return this.#trackFailures(() =>
			this.#enqueue(async () =>
				this.#accept(await this.#client.updatePattern(this.pattern.id, { kept_as_set: true }))
			)
		);
	}

	/**
	 * Gives each group of designs a pattern of its own, after storing what is not stored yet: the
	 * new patterns take over her notes and names. The dialog she splits in shows a failure itself.
	 */
	async split(groups: number[][], namedAfter: NamedAfter): Promise<SplitOutcome> {
		this.#splitting = true;
		try {
			if (!(await this.flush())) return { error: this.#lastFailure };
			const result = await this.#client.splitPattern(this.pattern.id, groups, namedAfter);
			if (result.remaining) this.#accept(result.remaining);
			else this.#client.forgetUploadOf(this.pattern.id);
			void this.#client.refreshLibrary().catch(() => undefined);
			return result;
		} catch (error) {
			return { error: failureText(error) };
		} finally {
			this.#splitting = false;
		}
	}

	/**
	 * Her session ended: what is not stored waits for the editor she opens after signing in,
	 * and nothing more is sent from here.
	 */
	handOverUnsavedChanges(): void {
		this.additions.cancel();
		for (const timer of this.#timers.values()) clearTimeout(timer);
		this.#timers.clear();
		const drafts = Object.fromEntries(
			(Object.entries(this.#drafts) as [Field, DraftValue][]).filter(
				([field, value]) => !isMissingName(field, value) && !this.#isStored(field, value)
			)
		);
		handOver({ patternId: this.pattern.id, drafts, handedOverAt: Date.now() });
	}

	/** Takes up changes handed over by an earlier editor of this pattern. */
	takeOverChanges(drafts: Drafts): void {
		for (const [field, value] of Object.entries(drafts) as [Field, DraftValue][]) {
			const target = designField(field);
			if (target && !this.pattern.designs.some((design) => design.id === target.designId)) continue;
			if (isTextField(field)) this.#type(field, value as string);
			else this.#choose(field, value);
		}
	}

	async #changeSuggestion(field: SuggestionField, state: SuggestionState): Promise<boolean> {
		const changed = await this.#storeSuggestion(() =>
			this.#client.setSuggestionState(this.pattern.id, field, state)
		);
		if (changed && state === 'accepted') this.#acceptedHere.add(field);
		else if (changed) this.#acceptedHere.delete(field);
		return changed;
	}

	#storeSuggestion(request: () => Promise<PatternDetail>): Promise<boolean> {
		return this.#trackFailures(() => this.#enqueue(async () => this.#accept(await request())));
	}

	#forgetDraft(field: Field): void {
		clearTimeout(this.#timers.get(field));
		this.#timers.delete(field);
		delete this.#drafts[field];
		delete this.#accepted[field];
	}

	#followSuggestions(job: JobOut): void {
		if (this.#closed) return;
		clearTimeout(this.#suggestionTimer);
		this.#suggestionJob = job.id;
		if (willAskForSuggestions(job)) {
			this.#suggestionTimer = setTimeout(
				() => void this.#pollSuggestions(job.id),
				SUGGESTION_POLL_MS
			);
			return;
		}
		void this.#followNextSuggestionJob(job.id);
	}

	/** An upload hands its request to a job of its own, which the banner follows next. */
	async #followNextSuggestionJob(finishedJobId: string): Promise<void> {
		let next: JobOut | undefined;
		try {
			next = this.#suggestionJobAmong(await this.#client.listActiveJobs(), finishedJobId);
		} catch (error) {
			if (this.#closed || this.#suggestionJob !== finishedJobId) return;
			if (!(error instanceof ApiFailure && error.status !== null)) {
				this.#suggestionTimer = setTimeout(
					() => void this.#followNextSuggestionJob(finishedJobId),
					SUGGESTION_POLL_MS
				);
				return;
			}
		}
		if (this.#closed || this.#suggestionJob !== finishedJobId) return;
		if (next) {
			this.#followSuggestions(next);
			return;
		}
		this.#suggestionJob = null;
		void this.#reload();
	}

	#suggestionJobAmong(jobs: JobOut[], excludedJobId?: string): JobOut | undefined {
		return jobs.find(
			(candidate) =>
				candidate.id !== excludedJobId &&
				candidate.pattern_id === this.pattern.id &&
				willAskForSuggestions(candidate)
		);
	}

	async #pollSuggestions(jobId: string): Promise<void> {
		let job: JobOut;
		try {
			job = await this.#client.getJob(jobId);
		} catch (error) {
			if (this.#closed || this.#suggestionJob !== jobId) return;
			if (error instanceof ApiFailure && error.status !== null) {
				this.#suggestionJob = null;
				if (!isSignInRequired(error)) void this.#reload();
				return;
			}
			this.#suggestionTimer = setTimeout(
				() => void this.#pollSuggestions(jobId),
				SUGGESTION_POLL_MS
			);
			return;
		}
		if (this.#suggestionJob === jobId) this.#followSuggestions(job);
	}

	/** Takes up what the server holds now; what she has not stored yet stays on screen. */
	#reload(): Promise<void> {
		return this.#enqueue(async () => {
			const fresh = await this.#client.getPattern(this.pattern.id).catch(() => null);
			if (fresh && !this.#closed) this.#accept(fresh);
		});
	}

	/**
	 * An upload runs beside the other requests, so its answer can be older than one that came
	 * before it. The pattern is loaded again in turn instead.
	 */
	async #sendAddition(addition: Addition, signal: AbortSignal): Promise<void> {
		const answer = await this.#client.addFile(this.pattern.id, addition.file, {
			onlyPhotos: addition.kind === 'photo',
			onProgress: (sentBytes, totalBytes) => addition.reportProgress(sentBytes, totalBytes),
			signal
		});
		await this.#enqueue(async () => {
			const fresh = await this.#client.getPattern(this.pattern.id).catch(() => null);
			this.#accept(fresh ?? answer);
		});
		void this.#client.refreshLibrary().catch(() => undefined);
	}

	/**
	 * A file that leaves its design can empty it, which changes the library counts. A request that
	 * answers null left everything as it was.
	 */
	async #changeFiles(request: () => Promise<PatternDetail | null>): Promise<boolean> {
		this.#fileChanges += 1;
		try {
			const changed = await this.#trackFailures(() =>
				this.#enqueue(async () => {
					const answer = await request();
					if (answer) this.#accept(answer);
				})
			);
			if (changed) void this.#client.refreshLibrary().catch(() => undefined);
			return changed;
		} finally {
			this.#fileChanges -= 1;
		}
	}

	#value<K extends keyof FieldValues>(field: K): FieldValues[K] {
		return this.#current(field) as FieldValues[K];
	}

	#designValue(field: TextField): string {
		return this.#current(field) as string;
	}

	#current(field: Field): DraftValue {
		return field in this.#drafts ? (this.#drafts[field] as DraftValue) : this.#storedValue(field);
	}

	#storedValue(field: Field): DraftValue {
		const pattern = this.pattern;
		switch (field) {
			case 'title':
				return pattern.title;
			case 'notes':
				return pattern.notes;
			case 'category':
				return pattern.category;
			case 'tags':
				return pattern.tags;
			case 'cover':
				return pattern.images.find((image) => image.is_cover)?.id ?? pattern.cover?.id ?? null;
		}
		const target = designField(field);
		const design = pattern.designs.find((candidate) => candidate.id === target?.designId);
		return design && target ? design[target.key] : '';
	}

	#type(field: TextField, value: string): void {
		this.#drafts[field] = value;
		clearTimeout(this.#timers.get(field));
		if (isMissingName(field, value)) {
			this.#timers.delete(field);
			return;
		}
		this.#timers.set(
			field,
			setTimeout(() => void this.#send(field), TEXT_PAUSE_MS)
		);
	}

	#choose(field: ChoiceField, value: DraftValue): void {
		this.#drafts[field] = value;
		void this.#send(field);
	}

	#unsentFields(): Field[] {
		return (Object.keys(this.#drafts) as Field[]).filter(
			(field) =>
				!isMissingName(field, this.#drafts[field]) &&
				(this.#timers.has(field) ||
					(!this.#queuedFields.has(field) &&
						!this.#sendingFields.has(field) &&
						!this.#isStored(field, this.#drafts[field])))
		);
	}

	#isStored(field: Field, value: DraftValue | undefined): boolean {
		return sameValue(value, this.#storedValue(field)) || sameValue(value, this.#accepted[field]);
	}

	#send(field: Field): Promise<void> {
		clearTimeout(this.#timers.get(field));
		this.#timers.delete(field);
		if (this.#queuedFields.has(field)) return this.#queue;
		this.#queuedFields.add(field);
		return this.#enqueue(async () => {
			this.#queuedFields.delete(field);
			const value = this.#drafts[field];
			if (value === undefined || isMissingName(field, value)) return;
			this.#sendingFields.add(field);
			try {
				if (!this.#isStored(field, value)) {
					this.#accept(await this.#request(field, value));
					this.#accepted[field] = value;
				}
			} finally {
				this.#sendingFields.delete(field);
			}
			this.#dropDraft(field, value);
		});
	}

	#request(field: Field, value: DraftValue): Promise<PatternDetail> {
		const patternId = this.pattern.id;
		switch (field) {
			case 'title':
				return this.#client.updatePattern(patternId, { title: value as string });
			case 'notes':
				return this.#client.updatePattern(patternId, { notes: value as string });
			case 'category':
				return this.#client.updatePattern(patternId, {
					category_id: (value as CategoryRef | null)?.id ?? null
				});
			case 'tags':
				return this.#client.updatePattern(patternId, { tags: value as string[] });
			case 'cover':
				return this.#client.updatePattern(patternId, { cover_image_id: value as number });
		}
		const target = designField(field);
		if (!target) throw new Error(`Unknown field ${field}`);
		return this.#client.updateDesign(target.designId, { [target.key]: value });
	}

	/** Forgets a draft once the server holds it, unless she kept typing or still edits the field. */
	#dropDraft(field: Field, sent: DraftValue): void {
		if (this.#focused.has(field) || this.#timers.has(field)) return;
		if (!sameValue(this.#drafts[field], sent)) return;
		delete this.#drafts[field];
		delete this.#accepted[field];
	}

	#enqueue(request: () => Promise<void>): Promise<void> {
		const run = async () => {
			this.#inFlight += 1;
			try {
				await request();
			} catch (error) {
				this.#report(error);
			} finally {
				this.#inFlight -= 1;
			}
		};
		const next = this.#queue.then(run);
		this.#queue = next;
		return next;
	}

	#accept(answer: PatternDetail): void {
		this.pattern = answer;
		const exists = (designId: number) => answer.designs.some((design) => design.id === designId);
		for (const field of Object.keys(this.#drafts) as Field[]) {
			const target = designField(field);
			if (target && !exists(target.designId)) {
				delete this.#drafts[field];
				delete this.#accepted[field];
			}
		}
		const { cover } = this.#drafts;
		if (cover != null && !answer.images.some(({ id }) => id === cover)) this.#forgetDraft('cover');
	}

	async #storeFields(): Promise<void> {
		await Promise.all(this.#unsentFields().map((field) => this.#send(field)));
		await this.#settled();
	}

	async #settled(): Promise<void> {
		let tail: Promise<void>;
		do {
			tail = this.#queue;
			await tail;
		} while (tail !== this.#queue);
	}

	#report(error: unknown): void {
		// A change turned away for a sign-in waits for the editor she opens after signing in.
		this.#reportText(failureText(error), { waits: isSignInRequired(error) });
	}

	#reportText(text: string, { waits = false } = {}): void {
		this.#failures += 1;
		this.#lastFailure = text;
		if (this.#splitting) return;
		const notStored = this.#flushing > 0 && !waits;
		toasts.show(notStored ? t('editor.notStored', { error: text }) : text, { tone: 'danger' });
	}

	async #trackFailures(work: () => Promise<unknown>): Promise<boolean> {
		const before = this.#failures;
		await work();
		return this.#failures === before;
	}
}

export function createEditor(detail: PatternDetail, client?: EditorClient): Editor {
	const editor = new Editor(detail, client);
	const changes = takeHandedOver();
	if (changes?.patternId === detail.id) editor.takeOverChanges(changes.drafts);
	return editor;
}
