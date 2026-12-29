import { SvelteMap } from 'svelte/reactivity';
import type { PatternSummary } from '#lib/api/patterns.js';

/** One pattern alone is no set. */
const MIN_TO_MERGE = 2;

/**
 * The patterns picked in the library to be merged. It outlives the list that shows them, so a
 * search, a filter or a change of the view keeps what was picked.
 */
export class PatternSelection {
	active = $state(false);
	#picked = new SvelteMap<number, PatternSummary>();

	/** In the order they were picked. */
	get patterns(): PatternSummary[] {
		return [...this.#picked.values()];
	}

	get canMerge(): boolean {
		return this.#picked.size >= MIN_TO_MERGE;
	}

	has(patternId: number): boolean {
		return this.#picked.has(patternId);
	}

	start(): void {
		this.active = true;
	}

	toggle(pattern: PatternSummary): void {
		if (!this.#picked.delete(pattern.id)) this.#picked.set(pattern.id, pattern);
	}

	stop(): void {
		this.active = false;
		this.#picked.clear();
	}
}

export const patternSelection = new PatternSelection();
