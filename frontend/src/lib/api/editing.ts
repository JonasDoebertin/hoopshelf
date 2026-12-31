import { api } from './client.js';
import { dataOrFailure, noContentOrFailure } from './failure.js';
import type { PatternDetail } from './patterns.js';
import type { components } from './schema.js';

export type CategoryOut = components['schemas']['CategoryOut'];
export type CategoryList = components['schemas']['CategoryList'];
export type TagOut = components['schemas']['TagOut'];
export type CategoryRef = components['schemas']['CategoryRef'];
export type PatternUpdate = components['schemas']['PatternUpdate'];
export type DesignUpdate = components['schemas']['DesignUpdate'];

export function updatePattern(patternId: number, body: PatternUpdate): Promise<PatternDetail> {
	return dataOrFailure(
		api.PATCH('/api/patterns/{pattern_id}', {
			params: { path: { pattern_id: patternId } },
			body
		})
	);
}

export function deletePattern(patternId: number): Promise<void> {
	return noContentOrFailure(
		api.DELETE('/api/patterns/{pattern_id}', { params: { path: { pattern_id: patternId } } })
	);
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

/** Renames a file; `stem` is the new name without its extension, which stays. */
export function renameFile(fileId: number, stem: string): Promise<PatternDetail> {
	return dataOrFailure(
		api.POST('/api/files/{file_id}/rename', {
			params: { path: { file_id: fileId } },
			body: { stem }
		})
	);
}

export function setPhotoHidden(imageId: number, isHidden: boolean): Promise<PatternDetail> {
	return dataOrFailure(
		api.PATCH('/api/images/{image_id}', {
			params: { path: { image_id: imageId } },
			body: { is_hidden: isHidden }
		})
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

export function deleteCategory(categoryId: number): Promise<void> {
	return noContentOrFailure(
		api.DELETE('/api/categories/{category_id}', { params: { path: { category_id: categoryId } } })
	);
}

export async function listCategories(fetch: typeof globalThis.fetch): Promise<CategoryOut[]> {
	return (await loadCategoryList(fetch)).categories;
}

/** The categories, and the names of the default ones the library does not have. */
export function loadCategoryList(fetch: typeof globalThis.fetch): Promise<CategoryList> {
	return dataOrFailure(api.GET('/api/categories', { fetch }));
}

export function addMissingDefaultCategories(): Promise<CategoryList> {
	return dataOrFailure(api.POST('/api/categories/defaults'));
}

export const TAG_NAME_MAX_LENGTH = 50;
export const DESIGN_COMMENT_MAX_LENGTH = 2000;
export const FILE_STEM_MAX_LENGTH = 200;

export async function suggestTags(query: string): Promise<string[]> {
	const { tags } = await dataOrFailure(
		api.GET('/api/tags', { params: { query: { q: query.slice(0, TAG_NAME_MAX_LENGTH) } } })
	);
	return tags.map((tag) => tag.name);
}

/** Every tag by name, with the number of patterns that have it. */
export async function listTags(fetch: typeof globalThis.fetch): Promise<TagOut[]> {
	return (await dataOrFailure(api.GET('/api/tags/all', { fetch }))).tags;
}

export function renameTag(tagId: number, name: string): Promise<TagOut> {
	return dataOrFailure(
		api.PATCH('/api/tags/{tag_id}', { params: { path: { tag_id: tagId } }, body: { name } })
	);
}

/** Gives the patterns of a tag another one instead and answers that one. */
export function mergeTag(tagId: number, intoTagId: number): Promise<TagOut> {
	return dataOrFailure(
		api.POST('/api/tags/{tag_id}/merge', {
			params: { path: { tag_id: tagId } },
			body: { into_tag_id: intoTagId }
		})
	);
}

export function deleteTag(tagId: number): Promise<void> {
	return noContentOrFailure(
		api.DELETE('/api/tags/{tag_id}', { params: { path: { tag_id: tagId } } })
	);
}
