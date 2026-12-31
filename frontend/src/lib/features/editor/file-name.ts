/** Splits "Garnliste.xlsx" into its name and ".xlsx", which a new name keeps. */
export function splitFileName(name: string): { stem: string; extension: string } {
	const dot = name.lastIndexOf('.');
	if (dot <= 0 || dot === name.length - 1) return { stem: name, extension: '' };
	return { stem: name.slice(0, dot), extension: name.slice(dot) };
}
