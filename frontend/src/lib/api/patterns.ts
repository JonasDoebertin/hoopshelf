import { api } from './client.js';
import { ApiFailure, dataOrFailure } from './failure.js';
import type { components, operations } from './schema.js';

export type PatternSummary = components['schemas']['PatternSummary'];
export type PatternPage = components['schemas']['PatternList'];
export type PatternDetail = components['schemas']['PatternDetail'];
export type PatternListQuery = NonNullable<operations['list_patterns']['parameters']['query']>;

export const PATTERN_PAGE_SIZE = 60;
/** The longest search text the pattern list accepts, in characters. */
export const SEARCH_TEXT_MAX_LENGTH = 200;
/** The most tags the pattern list filters by at once. */
export const TAG_FILTER_MAX_COUNT = 20;
const NOT_FOUND = 404;

export async function listPatterns(
	fetch: typeof globalThis.fetch,
	{ offset = 0, limit = PATTERN_PAGE_SIZE, ...filters }: PatternListQuery = {},
	{ signal }: { signal?: AbortSignal } = {}
): Promise<PatternPage> {
	const { data, response } = await api.GET('/api/patterns', {
		fetch,
		signal,
		params: { query: { ...filters, limit, offset } }
	});
	if (!data) throw new Error(`Listing patterns answered ${response.status}`);
	return data;
}

/** Answers null when there is no pattern with this id. */
export async function getPatternDetail(
	fetch: typeof globalThis.fetch,
	patternId: number
): Promise<PatternDetail | null> {
	try {
		return await dataOrFailure(
			api.GET('/api/patterns/{pattern_id}', {
				fetch,
				params: { path: { pattern_id: patternId } }
			})
		);
	} catch (failure) {
		if (failure instanceof ApiFailure && failure.status === NOT_FOUND) return null;
		throw failure;
	}
}
