import { api } from './client.js';
import type { components } from './schema.js';

export type PatternSummary = components['schemas']['PatternSummary'];
export type PatternPage = components['schemas']['PatternList'];

export const PATTERN_PAGE_SIZE = 60;
const LOOKUP_PAGE_SIZE = 200;

export async function listPatterns(
	fetch: typeof globalThis.fetch,
	{ offset = 0, limit = PATTERN_PAGE_SIZE }: { offset?: number; limit?: number } = {}
): Promise<PatternPage> {
	const { data, response } = await api.GET('/api/patterns', {
		fetch,
		params: { query: { limit, offset } }
	});
	if (!data) throw new Error(`Listing patterns answered ${response.status}`);
	return data;
}

/** Looks a pattern up in the list, since there is no endpoint for a single pattern yet. */
export async function findPatternSummary(
	fetch: typeof globalThis.fetch,
	patternId: number
): Promise<PatternSummary | null> {
	for (let offset = 0; ; offset += LOOKUP_PAGE_SIZE) {
		const page = await listPatterns(fetch, { offset, limit: LOOKUP_PAGE_SIZE });
		const found = page.items.find((pattern) => pattern.id === patternId);
		if (found) return found;
		if (page.items.length < LOOKUP_PAGE_SIZE) return null;
	}
}
