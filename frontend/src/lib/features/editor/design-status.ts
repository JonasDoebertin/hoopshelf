import type { components } from '#lib/api/schema.js';
import type { FileChipState } from '#lib/components/FileChip.svelte';
import { formatDimensions, formatNumber } from '#lib/format/format.js';
import { t } from '#lib/i18n/index.svelte.js';

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

export type DesignChip = {
	format: string;
	state: Exclude<FileChipState, 'open' | 'instruction'>;
	/** The files of this format: none when it is missing, more than one when it is doubled. */
	files: FileOut[];
};

function embroideryFiles(design: DesignOut): FileOut[] {
	return design.files.filter((file) => file.kind === 'embroidery' && file.format);
}

function presentFormats(design: DesignOut): string[] {
	return [...new Set(embroideryFiles(design).map((file) => file.format as string))];
}

/** One chip per format, in the order of the pattern's formats, missing ones in their place. */
export function designChips(design: DesignOut, formatOrder: string[]): DesignChip[] {
	const files = embroideryFiles(design);
	const lone = isLoneFlagged(design);
	const present = presentFormats(design).map((format): DesignChip => {
		const ofFormat = files.filter((file) => file.format === format);
		const flagged = lone || ofFormat.length > 1;
		const state = flagged ? 'flagged' : ofFormat[0].is_preferred ? 'preferred' : 'default';
		return { format, state, files: ofFormat };
	});
	const strayFormat = present.length === 1 && design.missing_formats.length > 0;
	const missing = (strayFormat ? [] : design.missing_formats).map((format): DesignChip => ({
		format,
		state: 'missing',
		files: []
	}));
	const position = (format: string) => {
		const index = formatOrder.indexOf(format);
		return index === -1 ? formatOrder.length : index;
	};
	return [...present, ...missing].sort((a, b) => position(a.format) - position(b.format));
}

/** Up to this many chips fit beside the name of a design. */
const MAX_CHIPS_BESIDE_NAME = 3;

/** Whether the chips stand below the names: all rows of a set use the same form. */
export function needsChipsBelow(designs: DesignOut[], formatOrder: string[]): boolean {
	return designs.some(
		(design) =>
			designChips(design, formatOrder).length + design.instructions.length > MAX_CHIPS_BESIDE_NAME
	);
}

/** What is wrong with a design in a few words, or null when nothing is. */
export function designIssue(design: DesignOut, duplicateOf: string | null = null): string | null {
	const formats = presentFormats(design);
	if (design.missing_formats.length > 0 && formats.length === 1) {
		return t('designList.only', { format: formats[0] });
	}
	if (design.missing_formats.length > 0) {
		return t('designList.missing', {
			count: design.missing_formats.length,
			formats: design.missing_formats.join(', ')
		});
	}
	if (design.duplicate_formats.length > 0) {
		return t('designList.doubled', { formats: design.duplicate_formats.join(', ') });
	}
	if (duplicateOf) return t('designList.sameFiles', { pattern: duplicateOf });
	return null;
}

/** "4.8 x 5.0 cm · 2,800 st." */
export function designSpecs(design: DesignOut): string {
	const size =
		design.width_mm !== null && design.height_mm !== null
			? formatDimensions(design.width_mm, design.height_mm)
			: null;
	const stitches =
		design.stitch_count === null
			? null
			: t('designList.stitches', { stitches: formatNumber(design.stitch_count, 0) });
	return [size, stitches].filter(Boolean).join(' · ');
}

/**
 * The sentence of the "needs a look" banner. It names the stray design and the design it
 * probably belongs to when there is exactly one such pair, and gives the count otherwise.
 */
export function needsLookSentence(
	designs: DesignOut[],
	needsLookCount: number,
	nameOf: (design: DesignOut) => string
): string {
	const strays = designs.filter((design) => design.likely_match_design_id !== null);
	const [stray] = strays;
	const match = designs.find((design) => design.id === stray?.likely_match_design_id);
	const strayFormats = stray ? presentFormats(stray) : [];
	if (strays.length === 1 && match && strayFormats.length === 1) {
		return t('needsLook.pair', {
			count: needsLookCount,
			design: nameOf(stray),
			format: strayFormats[0],
			match: nameOf(match)
		});
	}
	return t('needsLook.count', { count: needsLookCount });
}

/**
 * Whether the design has no other files, so that moving this one removes the design. The
 * companions of an EXP move with it.
 */
export function isOnlyFile(design: DesignOut | undefined, file: FileOut): boolean {
	const moving = new Set([file.id, ...file.companion_ids]);
	return design !== undefined && design.files.every(({ id }) => moving.has(id));
}

/** Whether a design needs a look because it has one embroidery file; companions do not count. */
export function isLoneFlagged(design: DesignOut): boolean {
	return design.needs_look && embroideryFiles(design).length === 1;
}

const naturalOrder = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

export function compareNames(a: string, b: string): number {
	return naturalOrder.compare(a, b);
}
