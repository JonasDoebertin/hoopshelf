import { describe, expect, it } from 'vitest';
import type { PatternSummary } from '#lib/api/patterns.js';
import { PatternSelection } from './pattern-selection.svelte.js';

const pattern = (id: number) => ({ id }) as PatternSummary;

describe('PatternSelection', () => {
	it('needs two patterns to merge and keeps the order they were picked in', () => {
		const selection = new PatternSelection();
		selection.start();

		selection.toggle(pattern(2));
		expect(selection.canMerge).toBe(false);
		selection.toggle(pattern(1));

		expect(selection.canMerge).toBe(true);
		expect(selection.patterns.map(({ id }) => id)).toEqual([2, 1]);
	});

	it('lets go of a pattern picked twice and of everything once it stops', () => {
		const selection = new PatternSelection();
		selection.start();
		selection.toggle(pattern(1));
		selection.toggle(pattern(2));

		selection.toggle(pattern(1));
		expect(selection.has(1)).toBe(false);

		selection.stop();
		expect(selection.active).toBe(false);
		expect(selection.patterns).toEqual([]);
	});
});
