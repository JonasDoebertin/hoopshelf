import { beforeEach, describe, expect, it, vi } from 'vitest';
import { listCategories, suggestTags } from '#lib/api/editing.js';
import { LibraryTaxonomy } from './taxonomy.svelte.js';

vi.mock('#lib/api/editing.js', () => ({ listCategories: vi.fn(), suggestTags: vi.fn() }));

const categories = [{ id: 1, name: 'Seasons', pattern_count: 2 }];

describe('LibraryTaxonomy', () => {
	beforeEach(() => {
		vi.mocked(listCategories).mockReset().mockResolvedValue(categories);
		vi.mocked(suggestTags).mockReset().mockResolvedValue(['leaf', 'gift']);
	});

	it('loads both lists once for several reloads in the same task', async () => {
		const taxonomy = new LibraryTaxonomy();

		taxonomy.reload();
		taxonomy.reload();

		await vi.waitFor(() => expect(taxonomy.tags).toEqual(['leaf', 'gift']));
		expect(taxonomy.categories).toEqual(categories);
		expect(listCategories).toHaveBeenCalledTimes(1);
		expect(suggestTags).toHaveBeenCalledWith('');
	});

	it('says so when a list cannot be loaded', async () => {
		vi.mocked(listCategories).mockRejectedValue(new Error('offline'));
		const taxonomy = new LibraryTaxonomy();

		taxonomy.reload();

		await vi.waitFor(() => expect(taxonomy.categoriesFailed).toBe(true));
		expect(taxonomy.tagsFailed).toBe(false);
	});

	it('asks for the tags that start with the filter and drops an older answer', async () => {
		let answerFirst!: (tags: string[]) => void;
		vi.mocked(suggestTags)
			.mockReturnValueOnce(new Promise((resolve) => (answerFirst = resolve)))
			.mockResolvedValueOnce(['baby']);
		const taxonomy = new LibraryTaxonomy();

		taxonomy.filterTags('b');
		taxonomy.filterTags('ba');
		await vi.waitFor(() => expect(taxonomy.tags).toEqual(['baby']));
		answerFirst(['bow']);
		await Promise.resolve();

		expect(taxonomy.tags).toEqual(['baby']);
		expect(suggestTags).toHaveBeenLastCalledWith('ba');
	});
});
