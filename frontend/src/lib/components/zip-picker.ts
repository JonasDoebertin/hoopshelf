export const ZIP_ACCEPT = '.zip,application/zip,application/x-zip-compressed';

export function takeChosenFiles(input: HTMLInputElement): File[] {
	const files = [...(input.files ?? [])];
	input.value = '';
	return files;
}
