import type { PatternDetail } from '#lib/api/patterns.js';

export type SplitChoice = 'motif' | 'design' | 'take-out';

type Pattern = Pick<PatternDetail, 'designs' | 'motifs'>;

export type NewPattern = {
	designIds: number[];
	title: string;
	thumbUrl: string | null;
};

/** Without a motif in several sizes, a pattern per motif is the same as one per design. */
export function splitChoices({ designs, motifs }: Pattern): SplitChoice[] {
	const perMotif = motifs.length > 1 && motifs.length < designs.length;
	return perMotif ? ['motif', 'design', 'take-out'] : ['design', 'take-out'];
}

export function newPatterns(
	{ designs, motifs }: Pattern,
	choice: Exclude<SplitChoice, 'take-out'>
): NewPattern[] {
	if (choice === 'design') {
		return designs.map((design) => ({
			designIds: [design.id],
			title: design.pattern_title,
			thumbUrl: design.thumb_url
		}));
	}
	return motifs.map((motif) => ({
		designIds: motif.design_ids,
		title: motif.title,
		thumbUrl: designs.find((design) => design.id === motif.design_ids[0])?.thumb_url ?? null
	}));
}

/** Something has to go and something has to stay; to split all of it, there are the other ways. */
export function canTakeOut({ designs }: Pattern, takenOut: ReadonlySet<number>): boolean {
	return takenOut.size > 0 && takenOut.size < designs.length;
}
