import { beforeEach, describe, expect, it, vi } from 'vitest';
import { getLicense } from '#lib/api/about.js';
import { ApiFailure } from '#lib/api/failure.js';
import { load } from './+page.js';

vi.mock('#lib/api/about.js', () => ({ getLicense: vi.fn() }));
vi.mock('#lib/features/settings/load.js', () => ({
	loadSettingsPage: vi.fn(() => Promise.resolve({ settings: 'loaded' }))
}));

const event = { fetch: vi.fn(), params: { id: '3' } } as unknown as Parameters<typeof load>[0];

describe('the license page load', () => {
	beforeEach(() => {
		vi.mocked(getLicense).mockReset();
	});

	it('hands over the license', async () => {
		const license = { id: 3, name: 'MIT' };
		vi.mocked(getLicense).mockResolvedValue(license as never);

		expect(await load(event)).toMatchObject({ settings: 'loaded', license });
	});

	it('turns a license the server does not know into null', async () => {
		vi.mocked(getLicense).mockRejectedValue(new ApiFailure(undefined, 404));

		expect(await load(event)).toMatchObject({ settings: 'loaded', license: null });
	});

	it('lets any other failure through', async () => {
		const failure = new ApiFailure(undefined, 500);
		vi.mocked(getLicense).mockRejectedValue(failure);

		await expect(load(event)).rejects.toBe(failure);
	});
});
