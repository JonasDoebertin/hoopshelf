import type { PatternPage, PatternSummary } from '#lib/api/patterns.js';

/** Answers the page of the current query that starts at `offset`, of `limit` or the page size. */
export type PageLoader = (offset: number, limit?: number) => Promise<PatternPage>;

/** The most patterns the list endpoint answers at once. */
export const MAX_PAGE_LIMIT = 200;

function withoutRepeats(items: PatternSummary[]): PatternSummary[] {
	return items.filter((item, index) => items.findIndex(({ id }) => id === item.id) === index);
}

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

	/**
	 * Shows the first page of a query. With `keep`, as when the same query is refreshed, it also
	 * loads the patterns up to that count before it replaces the list, so the pages she already
	 * scrolled through stay.
	 */
	async start(
		firstPage: Promise<PatternPage | null>,
		loadPage: PageLoader,
		{ keep = 0 }: { keep?: number } = {}
	): Promise<void> {
		const generation = ++this.#generation;
		this.#loadPage = loadPage;
		this.loading = true;
		this.loadingMore = false;
		this.moreFailed = false;
		let page = await firstPage;
		if (generation !== this.#generation) return;
		if (page && keep > page.items.length && page.total > page.items.length) {
			const rest = await this.#loadRange(loadPage, page.items.length, Math.min(keep, page.total));
			if (generation !== this.#generation) return;
			page = { items: withoutRepeats([...page.items, ...rest]), total: page.total };
		}
		this.loading = false;
		this.failed = page === null;
		if (page) {
			this.items = page.items;
			this.total = page.total;
		}
	}

	async #loadRange(loadPage: PageLoader, from: number, to: number): Promise<PatternSummary[]> {
		const items: PatternSummary[] = [];
		try {
			for (let offset = from; offset < to; offset += MAX_PAGE_LIMIT) {
				const page = await loadPage(offset, Math.min(MAX_PAGE_LIMIT, to - offset));
				items.push(...page.items);
				if (page.items.length === 0) break;
			}
		} catch {
			// The first page alone is still a correct list; scrolling loads the rest again.
		}
		return items;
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
