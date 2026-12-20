export const ZIP_ACCEPT = '.zip,application/zip';

export function takeChosenFiles(input: HTMLInputElement): File[] {
	const files = [...(input.files ?? [])];
	input.value = '';
	return files;
}
