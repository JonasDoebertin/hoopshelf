/** Long enough for any browser to have read the file before its address is let go. */
const RELEASE_DELAY_MS = 40_000;

/** Hands a file that is already in memory to the browser's downloads. */
export function saveFile(file: Blob, name: string): void {
	const address = URL.createObjectURL(file);
	const link = document.createElement('a');
	link.href = address;
	link.download = name;
	link.click();
	setTimeout(() => URL.revokeObjectURL(address), RELEASE_DELAY_MS);
}
