import { describe, expect, it } from 'vitest';
import { SEARCH_TEXT_MAX_LENGTH, TAG_FILTER_MAX_COUNT } from '#lib/api/patterns.js';
import {
	chooseView,
	DEFAULT_LIBRARY_QUERY,
	effectiveView,
	isSearching,
	parseLibraryQuery,
	toListParams,
	toSearchParams
} from './libraryQuery.js';

const url = (search: string) => new URL(`http://x/${search}`);

describe('parseLibraryQuery', () => {
	it('reads the search, the tags and the sort from the URL', () => {
		expect(parseLibraryQuery(url('?q=leaf&tag=a&tag=b&sort=title_asc'))).toEqual({
			q: 'leaf',
			status: null,
			category: null,
			tags: ['a', 'b'],
			sort: 'title_asc',
			view: null
		});
	});

	it('reads the status, the category and the view', () => {
		expect(parseLibraryQuery(url('?status=to_review&category=4&view=list'))).toEqual({
			...DEFAULT_LIBRARY_QUERY,
			status: 'to_review',
			category: 4,
			view: 'list'
		});
	});

	it('falls back to the defaults for values it does not know', () => {
		expect(
			parseLibraryQuery(url('?q=%20%20&status=gone&category=x&sort=random&view=table&tag='))
		).toEqual(DEFAULT_LIBRARY_QUERY);
	});

	it('cuts the search text and the tags to what the pattern list accepts', () => {
		const params = new URLSearchParams({ q: `${'ä'.repeat(199)}😀😀 more` });
		for (let index = 0; index < 25; index++) params.append('tag', `tag${index}`);

		const query = parseLibraryQuery({ searchParams: params });

		expect(Array.from(query.q)).toHaveLength(SEARCH_TEXT_MAX_LENGTH);
		expect(query.q.endsWith('ä😀')).toBe(true);
		expect(query.tags).toHaveLength(TAG_FILTER_MAX_COUNT);
		expect(query.tags.at(-1)).toBe('tag19');
	});

	it('keeps each tag once', () => {
		expect(parseLibraryQuery(url('?tag=leaf&tag=leaf')).tags).toEqual(['leaf']);
	});
});

describe('toSearchParams', () => {
	it('leaves the defaults out of the URL', () => {
		expect(toSearchParams(DEFAULT_LIBRARY_QUERY).toString()).toBe('');
	});

	it('writes every chosen value and repeats the tag parameter', () => {
		const params = toSearchParams({
			q: 'oak leaf',
			status: 'saved',
			category: 2,
			tags: ['leaf', 'gift'],
			sort: 'oldest',
			view: 'grid'
		});

		expect(params.toString()).toBe(
			'q=oak+leaf&status=saved&category=2&tag=leaf&tag=gift&sort=oldest&view=grid'
		);
	});

	it('reads back what it wrote', () => {
		const query = {
			...DEFAULT_LIBRARY_QUERY,
			q: 'eiche',
			tags: ['baby'],
			sort: 'title_desc' as const
		};

		expect(parseLibraryQuery(url(`?${toSearchParams(query)}`))).toEqual(query);
	});
});

describe('the view', () => {
	it('is the grid without a search and the list with one, unless she chose a view', () => {
		expect(effectiveView(DEFAULT_LIBRARY_QUERY)).toBe('grid');
		expect(effectiveView({ ...DEFAULT_LIBRARY_QUERY, q: 'leaf' })).toBe('list');
		expect(effectiveView({ ...DEFAULT_LIBRARY_QUERY, q: 'leaf', view: 'grid' })).toBe('grid');
	});

	it('is only written to the URL when it differs from the default', () => {
		expect(chooseView(DEFAULT_LIBRARY_QUERY, 'grid').view).toBeNull();
		expect(chooseView(DEFAULT_LIBRARY_QUERY, 'list').view).toBe('list');
		expect(chooseView({ ...DEFAULT_LIBRARY_QUERY, q: 'leaf' }, 'list').view).toBeNull();
		expect(chooseView({ ...DEFAULT_LIBRARY_QUERY, q: 'leaf' }, 'grid').view).toBe('grid');
	});
});

describe('a search text without a letter or digit', () => {
	const query = parseLibraryQuery(url('?q=%22*%20-'));

	it('stays in the URL but is no search', () => {
		expect(query.q).toBe('"* -');
		expect(isSearching(query)).toBe(false);
		expect(isSearching({ q: 'Æ' })).toBe(true);
		expect(isSearching({ q: '7' })).toBe(true);
	});

	it('keeps the grid and is not sent to the pattern list', () => {
		expect(effectiveView(query)).toBe('grid');
		expect(toListParams(query)).toEqual({ sort: 'newest' });
	});
});

describe('toListParams', () => {
	it('turns the query into the parameters of the pattern list', () => {
		expect(
			toListParams({
				...DEFAULT_LIBRARY_QUERY,
				q: 'leaf',
				status: 'to_review',
				category: 3,
				tags: ['gift']
			})
		).toEqual({ q: 'leaf', status: 'to_review', category_id: 3, tag: ['gift'], sort: 'newest' });
	});

	it('sends no filter that is not set', () => {
		expect(toListParams(DEFAULT_LIBRARY_QUERY)).toEqual({ sort: 'newest' });
	});
});
