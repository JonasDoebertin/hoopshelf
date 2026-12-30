import type { components } from '#lib/api/schema.js';
import { t } from '#lib/i18n/index.svelte.js';

type FileOut = components['schemas']['FileOut'];
export type InstructionOut = components['schemas']['InstructionOut'];

/** Up to this many instructions show their first page; more of them stand in a compact list. */
const MAX_PAGE_PREVIEWS = 2;

export const isCompactList = (instructions: InstructionOut[]) =>
	instructions.length > MAX_PAGE_PREVIEWS;

export function isInstruction(file: FileOut): file is InstructionOut {
	return 'document_type' in file;
}

export const documentType = (instruction: InstructionOut) =>
	instruction.document_type.toUpperCase();

/** "PDF · 4 pages" */
export function documentMeta(instruction: InstructionOut): string {
	const type = documentType(instruction);
	if (instruction.page_count === null) return type;
	return t('documentPreview.meta', {
		type,
		pages: t('documentPreview.pages', { count: instruction.page_count })
	});
}
