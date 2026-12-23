import { getPatternDetail, type PatternDetail } from '#lib/api/patterns.js';

/**
 * Loads the pattern of a finished upload whenever its id changes, for its cover. Must be
 * called during component initialisation.
 */
export function readyPattern(patternId: () => number | null): {
	readonly current: PatternDetail | null;
} {
	let detail = $state<PatternDetail | null>(null);

	$effect(() => {
		const id = patternId();
		detail = null;
		if (id === null) return;
		let current = true;
		getPatternDetail(fetch, id)
			.then((pattern) => {
				if (current) detail = pattern;
			})
			.catch(() => undefined);
		return () => {
			current = false;
		};
	});

	return {
		get current() {
			return detail;
		}
	};
}
