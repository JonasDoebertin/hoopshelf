import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '#lib/api/client.js';
import { ApiFailure } from '#lib/api/failure.js';
import { updateSettings } from '#lib/api/settings.js';
import { currentLocale, setLocale } from '#lib/i18n/index.svelte.js';
import { session } from './session.svelte.js';

vi.mock('#lib/api/client.js', () => ({ api: { GET: vi.fn() } }));
vi.mock('#lib/api/settings.js', () => ({ updateSettings: vi.fn() }));

type SessionAnswer = Awaited<ReturnType<typeof api.GET>>;

function sessionAnswer(language: string): SessionAnswer {
	return {
		data: {
			language,
			password_required: false,
			password_source: null,
			signed_in: true,
			version: '1.0.0'
		},
		response: new Response()
	} as unknown as SessionAnswer;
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

type SettingsAnswer = Awaited<ReturnType<typeof updateSettings>>;

describe('session language', () => {
	beforeEach(() => {
		setLocale('en');
		vi.mocked(api.GET).mockReset();
		vi.mocked(updateSettings).mockReset();
	});

	afterEach(() => {
		setLocale('en');
	});

	it('applies the stored language when the session loads', async () => {
		vi.mocked(api.GET).mockResolvedValue(sessionAnswer('de'));

		await session.load();

		expect(currentLocale()).toBe('de');
	});

	it('switches at once and stores the choice', async () => {
		vi.mocked(updateSettings).mockResolvedValue({ language: 'de' } as SettingsAnswer);

		const saved = session.chooseLanguage('de');

		expect(currentLocale()).toBe('de');
		await saved;
		expect(updateSettings).toHaveBeenCalledWith({ language: 'de' });
		expect(currentLocale()).toBe('de');
	});

	it('keeps a choice made while an older session answer was on its way', async () => {
		const olderAnswer = deferred<SessionAnswer>();
		vi.mocked(api.GET).mockReturnValue(olderAnswer.promise);
		vi.mocked(updateSettings).mockResolvedValue({ language: 'de' } as SettingsAnswer);

		const loading = session.load();
		await session.chooseLanguage('de');
		olderAnswer.settle(sessionAnswer('en'));
		await loading;

		expect(currentLocale()).toBe('de');
	});

	it('goes back to the previous language when the choice cannot be stored', async () => {
		const failure = new ApiFailure(undefined, null);
		vi.mocked(updateSettings).mockRejectedValue(failure);

		await expect(session.chooseLanguage('de')).rejects.toBe(failure);

		expect(currentLocale()).toBe('en');
	});

	it('does not go back when a newer choice followed the one that failed', async () => {
		const firstSave = deferred<SettingsAnswer>();
		vi.mocked(updateSettings)
			.mockReturnValueOnce(firstSave.promise)
			.mockResolvedValueOnce({ language: 'en' } as SettingsAnswer);

		const first = session.chooseLanguage('de');
		await session.chooseLanguage('en');
		vi.mocked(updateSettings).mockResolvedValueOnce({ language: 'de' } as SettingsAnswer);
		const third = session.chooseLanguage('de');
		firstSave.fail(new ApiFailure(undefined, null));
		await expect(first).rejects.toBeInstanceOf(ApiFailure);
		await third;

		expect(currentLocale()).toBe('de');
	});
});
