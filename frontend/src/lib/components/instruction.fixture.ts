import type { InstructionOut } from './instruction-files.js';

/** A PDF or DOCX as the API describes it, for tests. */
export function instructionFixture(id: number, name: string): InstructionOut {
	const isPdf = name.endsWith('.pdf');
	return {
		id,
		name,
		format: null,
		kind: 'instruction',
		size_bytes: 210 * 1024,
		companion_ids: [],
		archive_name: null,
		is_preferred: false,
		is_added: false,
		can_rename: true,
		download_url: `/api/files/${id}/download`,
		document_type: isPdf ? 'pdf' : 'docx',
		heading: null,
		page_count: isPdf ? 2 : null,
		view_url: isPdf ? `/api/files/${id}/view` : null,
		page_preview: null
	};
}
