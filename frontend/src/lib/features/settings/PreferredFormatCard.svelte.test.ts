import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { ApiFailure } from '#lib/api/failure.js';
import { refreshLibrary } from '#lib/api/refresh-library.js';
import { type Settings, updateSettings } from '#lib/api/settings.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import PreferredFormatCard from './PreferredFormatCard.svelte';

vi.mock('#lib/api/settings.js', () => ({ updateSettings: vi.fn() }));
vi.mock('#lib/api/refresh-library.js', () => ({ refreshLibrary: vi.fn(() => Promise.resolve()) }));

const choices: Settings['preferred_format_choices'] = [
	'EXP',
	'PES',
	'JEF',
	'DST',
	'VP3',
	'HUS',
	'XXX',
	'VIP',
	'SEW',
	'PEC',
	'SHV'
];

function storedAs(preferredFormat: Settings['preferred_format']): Settings {
	return { preferred_format: preferredFormat } as Settings;
}

function deferred<T>() {
	let settle!: (value: T) => void;
	let fail!: (reason: unknown) => void;
	const promise = new Promise<T>((resolve, reject) => {
		settle = resolve;
		fail = reject;
	});
	return { promise, settle, fail };
}

const radio = (code: string) => page.getByRole('radio', { name: new RegExp(`^${code}`) });

function tilesPerRow(): number {
	const tops = radio('EXP')
		.elements()
		.concat(choices.slice(1).map((code) => radio(code).element()))
		.map((input) => Math.round(input.getBoundingClientRect().top));
	return tops.filter((top) => top === tops[0]).length;
}

describe('PreferredFormatCard', () => {
	beforeEach(async () => {
		setLocale('en');
		vi.mocked(updateSettings).mockReset();
		vi.mocked(refreshLibrary).mockClear();
		await page.viewport(1280, 900);
	});

	it('stores a choice at once and refreshes the library', async () => {
		vi.mocked(updateSettings).mockResolvedValue(storedAs('PES'));
		await render(PreferredFormatCard, { preferredFormat: 'EXP', choices });

		await radio('PES').click();

		await expect.element(radio('PES')).toBeChecked();
		expect(updateSettings).toHaveBeenCalledWith({ preferred_format: 'PES' });
		await vi.waitFor(() => expect(refreshLibrary).toHaveBeenCalled());
	});

	it('keeps the newest choice when an older answer arrives late', async () => {
		const olderAnswer = deferred<Settings>();
		vi.mocked(updateSettings)
			.mockReturnValueOnce(olderAnswer.promise)
			.mockResolvedValueOnce(storedAs('JEF'));
		await render(PreferredFormatCard, { preferredFormat: 'EXP', choices });

		await radio('PES').click();
		await radio('JEF').click();
		await expect.element(radio('JEF')).toBeChecked();
		olderAnswer.settle(storedAs('PES'));
		await olderAnswer.promise;

		await expect.element(radio('JEF')).toBeChecked();
	});

	it('keeps the newest choice when an older one fails late', async () => {
		const olderAnswer = deferred<Settings>();
		vi.mocked(updateSettings)
			.mockReturnValueOnce(olderAnswer.promise)
			.mockResolvedValueOnce(storedAs('JEF'));
		await render(PreferredFormatCard, { preferredFormat: 'EXP', choices });

		await radio('PES').click();
		await radio('JEF').click();
		olderAnswer.fail(new ApiFailure(undefined, null));
		await olderAnswer.promise.catch(() => undefined);

		await expect.element(radio('JEF')).toBeChecked();
	});

	it('goes back to the stored choice when the newest one fails', async () => {
		vi.mocked(updateSettings).mockRejectedValue(new ApiFailure(undefined, null));
		await render(PreferredFormatCard, { preferredFormat: 'EXP', choices });

		await radio('PES').click();

		await expect.element(radio('EXP')).toBeChecked();
	});

	it('goes back to the stored choice, not an unanswered one, when the newest one fails', async () => {
		const olderAnswer = deferred<Settings>();
		vi.mocked(updateSettings)
			.mockReturnValueOnce(olderAnswer.promise)
			.mockRejectedValueOnce(new ApiFailure(undefined, null));
		await render(PreferredFormatCard, { preferredFormat: 'EXP', choices });

		await radio('PES').click();
		await radio('JEF').click();
		await expect.element(radio('EXP')).toBeChecked();

		olderAnswer.settle(storedAs('PES'));
		await expect.element(radio('PES')).toBeChecked();
	});

	it('names the machines in the language of the app', async () => {
		setLocale('de');
		await render(PreferredFormatCard, { preferredFormat: 'EXP', choices });

		await expect.element(radio('SEW')).toHaveAccessibleName('SEW Ältere Janome, Elna, Kenmore');
		await expect.element(radio('EXP')).toHaveAccessibleName('EXP Melco, Bernina');
	});

	it('shows four tiles per row on a laptop and a tablet and two on a phone', async () => {
		await render(PreferredFormatCard, { preferredFormat: 'EXP', choices });
		expect(tilesPerRow()).toBe(4);

		await page.viewport(834, 1194);
		await vi.waitFor(() => expect(tilesPerRow()).toBe(4));

		await page.viewport(390, 844);
		await vi.waitFor(() => expect(tilesPerRow()).toBe(2));
	});
});
