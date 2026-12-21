import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { SEARCH_TEXT_MAX_LENGTH } from '#lib/api/patterns.js';
import LibrarySearchField from './LibrarySearchField.svelte';

describe('LibrarySearchField', () => {
	it('takes no more text than the pattern list accepts', async () => {
		await render(LibrarySearchField, { placeholder: 'Search' });

		await expect
			.element(page.getByRole('searchbox'))
			.toHaveAttribute('maxlength', String(SEARCH_TEXT_MAX_LENGTH));
	});
});
