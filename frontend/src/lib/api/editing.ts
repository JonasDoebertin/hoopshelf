import { api } from './client.js';
import type { PatternDetail } from './patterns.js';
import type { components } from './schema.js';

export type CategoryOut = components['schemas']['CategoryOut'];
export type CategoryRef = components['schemas']['CategoryRef'];
export type PatternUpdate = components['schemas']['PatternUpdate'];
export type DesignUpdate = components['schemas']['DesignUpdate'];
type ErrorOut = components['schemas']['ErrorOut'];

/** A request the server answered with an error, or that never reached it. */
export class ApiFailure extends Error {
	constructor(
		readonly body: ErrorOut | undefined,
		readonly status: number | null
	) {
		super(body?.error.code ?? `status ${status ?? 'unknown'}`);
		this.name = 'ApiFailure';
	}
}

type Answer<T> = { data?: T; error?: unknown; response: Response };

export async function dataOrFailure<T>(request: Promise<Answer<T>>): Promise<T> {
	let answer: Answer<T>;
	try {
		answer = await request;
	} catch {
		throw new ApiFailure(undefined, null);
	}
	if (answer.data !== undefined) return answer.data;
	throw new ApiFailure(answer.error as ErrorOut | undefined, answer.response.status);
}

export function updatePattern(patternId: number, body: PatternUpdate): Promise<PatternDetail> {
	return dataOrFailure(
		api.PATCH('/api/patterns/{pattern_id}', {
			params: { path: { pattern_id: patternId } },
			body
		})
	);
}

export async function deletePattern(patternId: number): Promise<void> {
	let response: Response;
	let error: unknown;
	try {
		({ response, error } = await api.DELETE('/api/patterns/{pattern_id}', {
			params: { path: { pattern_id: patternId } }
		}));
	} catch {
		throw new ApiFailure(undefined, null);
	}
	if (!response.ok) throw new ApiFailure(error as ErrorOut | undefined, response.status);
}

export function updateDesign(designId: number, body: DesignUpdate): Promise<PatternDetail> {
	return dataOrFailure(
		api.PATCH('/api/designs/{design_id}', {
			params: { path: { design_id: designId } },
			body
		})
	);
}

export function moveFile(fileId: number, designId: number | null): Promise<PatternDetail> {
	return dataOrFailure(
		api.PATCH('/api/files/{file_id}', {
			params: { path: { file_id: fileId } },
			body: { design_id: designId }
		})
	);
}

export function deleteFile(fileId: number): Promise<PatternDetail> {
	return dataOrFailure(
		api.DELETE('/api/files/{file_id}', { params: { path: { file_id: fileId } } })
	);
}

export function createCategory(name: string): Promise<CategoryOut> {
	return dataOrFailure(api.POST('/api/categories', { body: { name } }));
}

export function renameCategory(categoryId: number, name: string): Promise<CategoryOut> {
	return dataOrFailure(
		api.PATCH('/api/categories/{category_id}', {
			params: { path: { category_id: categoryId } },
			body: { name }
		})
	);
}

export async function deleteCategory(categoryId: number): Promise<void> {
	let response: Response;
	let error: unknown;
	try {
		({ response, error } = await api.DELETE('/api/categories/{category_id}', {
			params: { path: { category_id: categoryId } }
		}));
	} catch {
		throw new ApiFailure(undefined, null);
	}
	if (!response.ok) throw new ApiFailure(error as ErrorOut | undefined, response.status);
}

export async function listCategories(fetch: typeof globalThis.fetch): Promise<CategoryOut[]> {
	const { categories } = await dataOrFailure(api.GET('/api/categories', { fetch }));
	return categories;
}

export const TAG_QUERY_MAX_LENGTH = 50;
export const DESIGN_COMMENT_MAX_LENGTH = 2000;

export async function suggestTags(query: string): Promise<string[]> {
	const { tags } = await dataOrFailure(
		api.GET('/api/tags', { params: { query: { q: query.slice(0, TAG_QUERY_MAX_LENGTH) } } })
	);
	return tags.map((tag) => tag.name);
}
