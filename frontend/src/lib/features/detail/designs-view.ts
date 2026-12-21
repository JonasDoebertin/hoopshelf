import type { components } from '#lib/api/schema.js';

export type DesignsView = 'tiles' | 'details';

export const DESIGNS_VIEW_STORAGE_KEY = 'hoopshelf.detail.designsView';
/** Sets with more designs than this open in tiles and can be filtered (D-60). */
export const LARGE_SET_MIN_DESIGNS = 13;

export function isLargeSet(designCount: number): boolean {
	return designCount >= LARGE_SET_MIN_DESIGNS;
}

/** The view she chose last time, if the browser lets the page keep it. */
export function storedDesignsView(): DesignsView | null {
	try {
		const stored = localStorage.getItem(DESIGNS_VIEW_STORAGE_KEY);
		return stored === 'tiles' || stored === 'details' ? stored : null;
	} catch {
		return null;
	}
}

export function storeDesignsView(view: DesignsView): void {
	try {
		localStorage.setItem(DESIGNS_VIEW_STORAGE_KEY, view);
	} catch {
		// Without storage the choice lasts as long as the page.
	}
}

type DesignOut = components['schemas']['DesignOut'];
type FileOut = components['schemas']['FileOut'];

/** Designs whose name contains the query, ignoring case; all of them for an empty query. */
export function filterDesigns(designs: DesignOut[], query: string): DesignOut[] {
	const needle = query.trim().toLocaleLowerCase();
	if (!needle) return designs;
	return designs.filter((design) => design.name.toLocaleLowerCase().includes(needle));
}

/** The design's files with the one in her machine's format first. */
export function filesPreferredFirst(design: DesignOut): FileOut[] {
	return [...design.files].sort((a, b) => Number(b.is_preferred) - Number(a.is_preferred));
}
