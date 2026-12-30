type Measures = {
	/** The width of every tag. */
	widths: number[];
	/** The width of the "+3" that stands for the tags left out. */
	moreWidth: number;
	gap: number;
	available: number;
};

/** How many of the tags fit in a line, leaving room for "+3" when some do not. At least one. */
export function fittingTagCount({ widths, moreWidth, gap, available }: Measures): number {
	const lineWidth = (count: number) =>
		widths.slice(0, count).reduce((total, width) => total + width, 0) +
		gap * Math.max(count - 1, 0);
	if (lineWidth(widths.length) <= available) return widths.length;
	let count = widths.length - 1;
	while (count > 1 && lineWidth(count) + gap + moreWidth > available) count--;
	return Math.max(count, 1);
}
