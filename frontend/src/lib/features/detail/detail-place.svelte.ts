export type DetailSection = 'designs' | 'notes' | 'instructions';

export type SavedDetailPlace = { section: DetailSection; designQuery: string };

/**
 * Where she is on one pattern page: the phone's tab and the filter of a large set. The phone and
 * the larger layout share it, so turning the screen between them keeps both.
 */
export class DetailPlace {
	section = $state<DetailSection>('designs');
	designQuery = $state('');

	save(): SavedDetailPlace {
		return { section: this.section, designQuery: this.designQuery };
	}

	restore({ section, designQuery }: SavedDetailPlace): void {
		this.section = section;
		this.designQuery = designQuery;
	}
}
