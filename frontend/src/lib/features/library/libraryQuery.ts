import {
	type PatternListQuery,
	SEARCH_TEXT_MAX_LENGTH,
	TAG_FILTER_MAX_COUNT
} from '#lib/api/patterns.js';

export const LIBRARY_SORTS = ['newest', 'oldest', 'title_asc', 'title_desc'] as const;
const STATUSES = ['to_review', 'saved'] as const;
const VIEWS = ['grid', 'list'] as const;

export type LibrarySort = (typeof LIBRARY_SORTS)[number];
export type LibraryStatus = (typeof STATUSES)[number];
export type LibraryViewMode = (typeof VIEWS)[number];

/** Everything that decides which patterns the list holds, in the order of the URL. */
export type LibraryFilters = {
	q: string;
	status: LibraryStatus | null;
	category: number | null;
	tags: string[];
	sort: LibrarySort;
};

/** The library view as the URL describes it. `view` is null while she has not chosen one. */
export type LibraryQuery = LibraryFilters & { view: LibraryViewMode | null };

type ReadableParams = Pick<URLSearchParams, 'get' | 'getAll'>;

export type PatternListParams = Omit<PatternListQuery, 'limit' | 'offset'>;

export const DEFAULT_LIBRARY_QUERY: LibraryQuery = {
	q: '',
	status: null,
	category: null,
	tags: [],
	sort: 'newest',
	view: null
};

function oneOf<T extends string>(allowed: readonly T[], value: string | null): T | null {
	return allowed.find((candidate) => candidate === value) ?? null;
}

function categoryId(value: string | null): number | null {
	const id = Number(value);
	return value && Number.isSafeInteger(id) && id > 0 ? id : null;
}

/** The text cut to the length the pattern list accepts, counted in characters as the API does. */
function searchText(value: string | null): string {
	return Array.from((value ?? '').trim())
		.slice(0, SEARCH_TEXT_MAX_LENGTH)
		.join('')
		.trim();
}

/**
 * Reads only the parameters that change the list, so a load function does not rerun for the view.
 * The search text and the tags are cut to what the pattern list accepts.
 */
export function parseLibraryFilters(params: ReadableParams): LibraryFilters {
	const tags = params
		.getAll('tag')
		.map((tag) => tag.trim())
		.filter(Boolean);
	return {
		q: searchText(params.get('q')),
		status: oneOf(STATUSES, params.get('status')),
		category: categoryId(params.get('category')),
		tags: [...new Set(tags)].slice(0, TAG_FILTER_MAX_COUNT),
		sort: oneOf(LIBRARY_SORTS, params.get('sort')) ?? DEFAULT_LIBRARY_QUERY.sort
	};
}

export function parseLibraryQuery(url: { searchParams: ReadableParams }): LibraryQuery {
	return {
		...parseLibraryFilters(url.searchParams),
		view: oneOf(VIEWS, url.searchParams.get('view'))
	};
}

export function toSearchParams(query: LibraryQuery): URLSearchParams {
	const params = new URLSearchParams();
	if (query.q) params.set('q', query.q);
	if (query.status) params.set('status', query.status);
	if (query.category !== null) params.set('category', String(query.category));
	for (const tag of query.tags) params.append('tag', tag);
	if (query.sort !== DEFAULT_LIBRARY_QUERY.sort) params.set('sort', query.sort);
	if (query.view) params.set('view', query.view);
	return params;
}

/** The address of a library route showing this query. */
export function libraryHref(pathname: string, query: LibraryQuery): string {
	const search = toSearchParams(query).toString();
	return search ? `${pathname}?${search}` : pathname;
}

/**
 * Whether the search text holds a letter or digit. The pattern list splits words at every other
 * character, so a text without one searches for nothing and the library shows unsearched.
 */
export function isSearching(filters: Pick<LibraryFilters, 'q'>): boolean {
	return /[\p{L}\p{N}]/u.test(filters.q);
}

function defaultView(query: LibraryQuery): LibraryViewMode {
	return isSearching(query) ? 'list' : 'grid';
}

/** Search results use the list unless she chose a view, because only rows have room for the match. */
export function effectiveView(query: LibraryQuery): LibraryViewMode {
	return query.view ?? defaultView(query);
}

export function chooseView(query: LibraryQuery, view: LibraryViewMode): LibraryQuery {
	return { ...query, view: view === defaultView(query) ? null : view };
}

export function hasFilters(query: LibraryFilters): boolean {
	return query.status !== null || query.category !== null || query.tags.length > 0;
}

export function toListParams(filters: LibraryFilters): PatternListParams {
	return {
		...(isSearching(filters) && { q: filters.q }),
		...(filters.status && { status: filters.status }),
		...(filters.category !== null && { category_id: filters.category }),
		...(filters.tags.length > 0 && { tag: filters.tags }),
		sort: filters.sort
	};
}
