import { api } from './client.js';
import { dataOrFailure } from './failure.js';
import type { PatternSummary } from './patterns.js';
import type { components } from './schema.js';

export type SplitResult = components['schemas']['SplitResult'];
export type NamedAfter = NonNullable<components['schemas']['SplitRequest']['named_after']>;
export type MergeRequest = components['schemas']['MergeRequest'];

export const PATTERN_TITLE_MAX_LENGTH = 200;

/** Each group of design ids becomes a pattern; designs in no group stay in the set. */
export function splitPattern(
	patternId: number,
	groups: number[][],
	namedAfter: NamedAfter
): Promise<SplitResult> {
	return dataOrFailure(
		api.POST('/api/patterns/{pattern_id}/split', {
			params: { path: { pattern_id: patternId } },
			body: { groups, named_after: namedAfter }
		})
	);
}

export function mergePatterns(body: MergeRequest): Promise<PatternSummary> {
	return dataOrFailure(api.POST('/api/patterns/merge', { body }));
}
