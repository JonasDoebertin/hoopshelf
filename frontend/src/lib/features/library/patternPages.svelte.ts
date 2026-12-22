import type { PatternPage, PatternSummary } from '#lib/api/patterns.js';

/**
 * Answers the page of the current query that starts at `offset`, of `limit` or the page size.
 * `signal` aborts the request once the query is no longer shown.
 */
export type PageLoader = (
	offset: number,
	limit: number | undefined,
	signal: AbortSignal
) => Promise<PatternPage>;

type StartOptions = {
	/** How many patterns to show at least, as when the same query is refreshed. */
	keep?: number;
	/** Aborts the request of `firstPage` once a newer query replaces it. */
	cancelFirstPage?: () => void;
};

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
	#requests = new AbortController();
	#cancelFirstPage: (() => void) | undefined;

	get hasMore(): boolean {
		return this.items !== null && this.items.length < this.total && !this.moreFailed;
	}

	/**
	 * Shows the first page of a query. With `keep`, as when the same query is refreshed, it also
	 * loads the patterns up to that count before it replaces the list, so the pages she already
	 * scrolled through stay. Answers whether the list shows this query, which it does not when a
	 * newer query replaced it in the meantime.
	 */
	async start(
		firstPage: Promise<PatternPage | null>,
		loadPage: PageLoader,
		{ keep = 0, cancelFirstPage }: StartOptions = {}
	): Promise<boolean> {
		const generation = ++this.#generation;
		this.#abortRequests({ keepingFirstPage: cancelFirstPage });
		this.#cancelFirstPage = cancelFirstPage;
		this.#loadPage = loadPage;
		this.loading = true;
		this.failed = false;
		this.loadingMore = false;
		this.moreFailed = false;
		let page = await firstPage;
		if (generation !== this.#generation) return false;
		if (page && keep > page.items.length && page.total > page.items.length) {
			const to = Math.min(keep, page.total);
			const rest = await this.#loadRange(loadPage, page.items.length, to);
			if (generation !== this.#generation) return false;
			page = { items: withoutRepeats([...page.items, ...rest]), total: page.total };
		}
		this.loading = false;
		this.failed = page === null;
		if (page) {
			this.items = page.items;
			this.total = page.total;
		}
		return true;
	}

	/** Aborts the requests of the query shown now, when she leaves the list. */
	stop(): void {
		this.#generation++;
		this.#abortRequests();
	}

	#abortRequests({ keepingFirstPage }: { keepingFirstPage?: () => void } = {}): void {
		this.#requests.abort();
		this.#requests = new AbortController();
		if (this.#cancelFirstPage !== keepingFirstPage) this.#cancelFirstPage?.();
		this.#cancelFirstPage = undefined;
	}

	async #loadRange(loadPage: PageLoader, from: number, to: number): Promise<PatternSummary[]> {
		const items: PatternSummary[] = [];
		const signal = this.#requests.signal;
		try {
			for (let offset = from; offset < to; offset += MAX_PAGE_LIMIT) {
				const page = await loadPage(offset, Math.min(MAX_PAGE_LIMIT, to - offset), signal);
				items.push(...page.items);
				if (page.items.length === 0) break;
			}
		} catch {
			// The first page alone is still a correct list; scrolling loads the rest again.
		}
		return items;
	}

	/** Asks for the next page again after it failed. */
	retryMore(): Promise<void> {
		this.moreFailed = false;
		return this.loadMore();
	}

	async loadMore(): Promise<void> {
		const items = this.items;
		const loadPage = this.#loadPage;
		if (!items || !loadPage || !this.hasMore || this.loadingMore || this.loading) return;
		const generation = this.#generation;
		this.loadingMore = true;
		try {
			const page = await loadPage(items.length, undefined, this.#requests.signal);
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
