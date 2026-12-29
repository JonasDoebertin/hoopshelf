import type { PatternDetail } from '#lib/api/patterns.js';

export type SplitChoice = 'zip' | 'motif' | 'design' | 'take-out';

type Pattern = Pick<PatternDetail, 'designs' | 'motifs' | 'designs_by_zip'>;

export type NewPattern = {
	designIds: number[];
	title: string;
	thumbUrl: string | null;
};

/** Without a motif in several sizes, a pattern per motif is the same as one per design. */
export function splitChoices({ designs, motifs, designs_by_zip }: Pattern): SplitChoice[] {
	const choices: SplitChoice[] = ['design', 'take-out'];
	if (motifs.length > 1 && motifs.length < designs.length) choices.unshift('motif');
	if (designs_by_zip.length > 1) choices.unshift('zip');
	return choices;
}

export function newPatterns(
	{ designs, motifs, designs_by_zip }: Pattern,
	choice: Exclude<SplitChoice, 'take-out'>
): NewPattern[] {
	if (choice === 'design') {
		return designs.map((design) => ({
			designIds: [design.id],
			title: design.pattern_title,
			thumbUrl: design.thumb_url
		}));
	}
	const groups = choice === 'zip' ? designs_by_zip : motifs;
	return groups.map(({ title, design_ids }) => ({
		designIds: design_ids,
		title,
		thumbUrl: designs.find((design) => design.id === design_ids[0])?.thumb_url ?? null
	}));
}

/** Something has to go and something has to stay; to split all of it, there are the other ways. */
export function takeOutProblem(
	{ designs }: Pick<Pattern, 'designs'>,
	takenOut: ReadonlySet<number>
): 'nothing-ticked' | 'everything-ticked' | null {
	if (takenOut.size === 0) return 'nothing-ticked';
	return takenOut.size < designs.length ? null : 'everything-ticked';
}
