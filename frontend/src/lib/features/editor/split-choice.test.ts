import { describe, expect, it } from 'vitest';
import type { PatternDetail } from '#lib/api/patterns.js';
import { newPatterns, splitChoices, takeOutProblem } from './split-choice.js';

const design = (id: number, title: string) => ({
	id,
	pattern_title: title,
	thumb_url: `/previews/${id}.png`
});

const leaves = {
	designs: [design(1, 'Oak 10x10'), design(2, 'Oak 13x18'), design(3, 'Acorn')],
	motifs: [
		{ title: 'Oak', design_ids: [1, 2] },
		{ title: 'Acorn', design_ids: [3] }
	],
	designs_by_zip: [{ title: 'Autumn', design_ids: [1, 2, 3] }]
} as unknown as PatternDetail;

const alphabet = {
	designs: [design(1, 'A'), design(2, 'B')],
	motifs: [
		{ title: 'A', design_ids: [1] },
		{ title: 'B', design_ids: [2] }
	],
	designs_by_zip: []
} as unknown as PatternDetail;

const oneMotif = {
	designs: [design(1, 'Fox 10x10'), design(2, 'Fox 13x18')],
	motifs: [{ title: 'Fox', design_ids: [1, 2] }],
	designs_by_zip: [{ title: 'Fox', design_ids: [1, 2] }]
} as unknown as PatternDetail;

const merged = {
	...leaves,
	designs_by_zip: [
		{ title: 'Oak and more', design_ids: [2, 1] },
		{ title: 'Little Acorn', design_ids: [3] }
	]
};

describe('splitChoices', () => {
	it('offers one pattern per motif first when sizes would stay together', () => {
		expect(splitChoices(leaves)).toEqual(['motif', 'design', 'take-out']);
	});

	it('leaves the motifs out when they match the designs or there is just one', () => {
		expect(splitChoices(alphabet)).toEqual(['design', 'take-out']);
		expect(splitChoices(oneMotif)).toEqual(['design', 'take-out']);
	});

	it('offers one pattern per original ZIP first when the designs came in several', () => {
		expect(splitChoices(merged)).toEqual(['zip', 'motif', 'design', 'take-out']);
	});
});

describe('newPatterns', () => {
	it('keeps the sizes of a motif together', () => {
		expect(newPatterns(leaves, 'motif')).toEqual([
			{ designIds: [1, 2], title: 'Oak', thumbUrl: '/previews/1.png' },
			{ designIds: [3], title: 'Acorn', thumbUrl: '/previews/3.png' }
		]);
	});

	it('gives every original ZIP its title back', () => {
		expect(newPatterns(merged, 'zip')).toEqual([
			{ designIds: [2, 1], title: 'Oak and more', thumbUrl: '/previews/2.png' },
			{ designIds: [3], title: 'Little Acorn', thumbUrl: '/previews/3.png' }
		]);
	});

	it('gives every design a pattern', () => {
		expect(newPatterns(leaves, 'design').map(({ title }) => title)).toEqual([
			'Oak 10x10',
			'Oak 13x18',
			'Acorn'
		]);
	});
});

describe('takeOutProblem', () => {
	it('needs a design that goes and one that stays', () => {
		expect(takeOutProblem(leaves, new Set())).toBe('nothing-ticked');
		expect(takeOutProblem(leaves, new Set([3]))).toBeNull();
		expect(takeOutProblem(leaves, new Set([1, 2, 3]))).toBe('everything-ticked');
	});
});
