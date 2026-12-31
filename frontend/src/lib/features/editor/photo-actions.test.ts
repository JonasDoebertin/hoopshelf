import { beforeEach, describe, expect, it, vi } from 'vitest';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { photoActions } from './photo-actions.js';

function labels(isAdded: boolean, isCover: boolean) {
	const file = { name: 'Leaves.jpg', is_added: isAdded, download_url: '/api/files/3/download' };
	return photoActions(file, {
		isCover,
		onsetcover: vi.fn(),
		onhide: vi.fn(),
		ondelete: vi.fn()
	}).map(({ label }) => label);
}

describe('photoActions', () => {
	beforeEach(() => setLocale('en'));

	it('hides a photo from the ZIP, which keeps its copy', () => {
		expect(labels(false, false)).toEqual(['Set as cover', 'Download photo', 'Hide photo']);
	});

	it('deletes a photo someone added', () => {
		expect(labels(true, false)).toEqual(['Set as cover', 'Download photo', 'Delete photo']);
	});

	it('does not offer the cover as the cover', () => {
		expect(labels(false, true)).toEqual(['Download photo', 'Hide photo']);
	});
});
