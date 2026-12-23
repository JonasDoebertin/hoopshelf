import { type CategoryOut, listCategories, suggestTags } from '#lib/api/editing.js';

/**
 * The categories and tags the filter menus offer. Tags come from the server as a prefix match
 * of `tagFilter`; an answer for an older filter text is dropped.
 */
export class LibraryTaxonomy {
	categories = $state<CategoryOut[]>([]);
	categoriesFailed = $state(false);
	tags = $state<string[]>([]);
	tagsFailed = $state(false);
	tagFilter = $state('');

	#tagRequest = 0;
	#reloadQueued = false;

	/** Loads both lists again; several calls in the same task load them once. */
	reload(): void {
		if (this.#reloadQueued) return;
		this.#reloadQueued = true;
		queueMicrotask(() => {
			this.#reloadQueued = false;
			void this.#loadCategories();
			void this.#loadTags();
		});
	}

	filterTags(text: string): void {
		if (text === this.tagFilter) return;
		this.tagFilter = text;
		void this.#loadTags();
	}

	async #loadCategories(): Promise<void> {
		try {
			this.categories = await listCategories(fetch);
			this.categoriesFailed = false;
		} catch {
			this.categoriesFailed = true;
		}
	}

	async #loadTags(): Promise<void> {
		const request = ++this.#tagRequest;
		try {
			const found = await suggestTags(this.tagFilter.trim());
			if (request !== this.#tagRequest) return;
			this.tags = found;
			this.tagsFailed = false;
		} catch {
			if (request === this.#tagRequest) this.tagsFailed = true;
		}
	}
}
