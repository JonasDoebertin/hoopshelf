import type { components } from '#lib/api/schema.js';

type DesignOut = components['schemas']['DesignOut'];

/** A design id, or "other" for the files of the pattern that are in no design. */
export type PickTarget = number | 'other';

export type DesignPickerProps = {
	title: string;
	designs: DesignOut[];
	nameOf: (design: DesignOut) => string;
	/** Where the file is now; null when it is in no design. */
	currentDesignId: number | null;
	/** Moving the file away leaves its design empty, which removes the design. */
	currentEmptiesOut?: boolean;
	/** An instruction leaves its design for the whole pattern instead of the other files. */
	forInstruction?: boolean;
	likelyMatchId?: number | null;
	/** What the likely match lacks, shown under its name. */
	likelyMatchNote?: string | null;
	/**
	 * A sheet on the phone: a tap or an arrow key only selects, and the sheet's own button moves
	 * the file. The highlight then always shows `selected`, the option that button names.
	 */
	selecting?: boolean;
	/** The option she picked last; the sheet moves the file there on confirm. */
	selected?: PickTarget;
	/** A popover focuses the filter at once; a sheet on the phone keeps the keyboard closed. */
	focusFilter?: boolean;
	onchoose: (target: PickTarget) => void;
};
