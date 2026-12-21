import type { PatternPage, PatternSummary } from '#lib/api/patterns.js';

/** Answers the page of the current query that starts at `offset`. */
export type PageLoader = (offset: number) => Promise<PatternPage>;

/**
 * The patterns of one library query, page by page. Every new query starts a new generation,
 * and an answer that arrives for an older generation is dropped.
 */
export class PatternPages {
	items = $state<PatternSummary[] | null>(null);
	total = $state(0);
	loading = $state(true);
	failed = $state(false);
	loadingMore = $state(false);
	moreFailed = $state(false);

	#generation = 0;
	#loadPage: PageLoader | null = null;

	get hasMore(): boolean {
		return this.items !== null && this.items.length < this.total && !this.moreFailed;
	}

	async start(firstPage: Promise<PatternPage | null>, loadPage: PageLoader): Promise<void> {
		const generation = ++this.#generation;
		this.#loadPage = loadPage;
		this.loading = true;
		this.loadingMore = false;
		this.moreFailed = false;
		const page = await firstPage;
		if (generation !== this.#generation) return;
		this.loading = false;
		this.failed = page === null;
		if (page) {
			this.items = page.items;
			this.total = page.total;
		}
	}

	async loadMore(): Promise<void> {
		const items = this.items;
		const loadPage = this.#loadPage;
		if (!items || !loadPage || !this.hasMore || this.loadingMore || this.loading) return;
		const generation = this.#generation;
		this.loadingMore = true;
		try {
			const page = await loadPage(items.length);
			if (generation !== this.#generation) return;
			const known = items.map((item) => item.id);
			const added = page.items.filter((item) => !known.includes(item.id));
			this.items = [...items, ...added];
			this.total = added.length > 0 ? page.total : this.items.length;
		} catch {
			if (generation === this.#generation) this.moreFailed = true;
		} finally {
			if (generation === this.#generation) this.loadingMore = false;
		}
	}
}
