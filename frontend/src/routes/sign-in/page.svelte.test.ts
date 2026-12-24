import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { goto } from '$app/navigation';
import { ApiFailure } from '#lib/api/failure.js';
import { signIn } from '#lib/api/session.js';
import { forgetHandedOverChangesUnlessFor } from '#lib/stores/editor.svelte.js';
import { session } from '#lib/stores/session.svelte.js';
import Page from './+page.svelte';
import { load } from './+page';

vi.mock('$app/navigation', () => ({ goto: vi.fn(() => Promise.resolve()) }));
vi.mock('#lib/api/session.js', () => ({ signIn: vi.fn() }));
vi.mock('#lib/stores/editor.svelte.js', () => ({ forgetHandedOverChangesUnlessFor: vi.fn() }));

type PasswordSource = 'env' | 'settings' | null;

function pageData(passwordSource: PasswordSource = 'env', next = '/') {
	return { data: { next, passwordSource } } as never;
}

const passwordField = () => page.getByLabelText('Password', { exact: true });

async function submit(password: string) {
	await passwordField().fill(password);
	await page.getByRole('button', { name: 'Open library' }).click();
}

function failure(status: number, code: string, params: Record<string, unknown> = {}) {
	return new ApiFailure({ error: { code, params } }, status);
}

describe('sign-in page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		vi.mocked(goto).mockReset();
		vi.mocked(goto).mockResolvedValue(undefined);
	});

	it('focuses the password field', async () => {
		await render(Page, pageData());

		await expect.element(page.getByRole('heading', { name: 'Hoopshelf' })).toBeVisible();
		await expect.element(page.getByText('Enter the password.')).toBeVisible();
		await expect.element(passwordField()).toHaveFocus();
	});

	it('names Docker as the way back for a password set there', async () => {
		await render(Page, pageData('env'));

		await expect
			.element(
				page.getByText('Forgot it? The password is set in your Docker setup (HOOPSHELF_PASSWORD).')
			)
			.toBeVisible();
	});

	it('tells how to replace a lost password set in the settings', async () => {
		await render(Page, pageData('settings'));

		await expect.element(page.getByText(/Forgot it\?/)).not.toBeInTheDocument();
		await expect
			.element(
				page.getByText(
					'Lost it? Set HOOPSHELF_PASSWORD in your Docker setup and restart. It replaces this password.'
				)
			)
			.toBeVisible();
	});

	it('opens the page she asked for after signing in', async () => {
		vi.mocked(signIn).mockResolvedValue();
		await render(Page, pageData('env', '/patterns/1/review'));

		await submit('secret');

		expect(signIn).toHaveBeenCalledWith('secret');
		expect(goto).toHaveBeenCalledWith('/patterns/1/review', {
			replace: true,
			refreshAll: true
		});
	});

	it('keeps edits handed over before the sign-in only for the page it opens', async () => {
		vi.mocked(signIn).mockResolvedValue();
		await render(Page, pageData('env', '/settings/language'));

		await submit('secret');

		await vi.waitFor(() => expect(goto).toHaveBeenCalled());
		expect(forgetHandedOverChangesUnlessFor).toHaveBeenCalledWith('/settings/language');
	});

	it('keeps edits handed over before a wrong password', async () => {
		vi.mocked(signIn).mockRejectedValue(failure(401, 'wrong_password'));
		await render(Page, pageData('env', '/settings/language'));

		await submit('wrong');

		await expect.element(passwordField()).toHaveFocus();
		expect(forgetHandedOverChangesUnlessFor).not.toHaveBeenCalled();
	});

	it('opens the library when the page she asked for cannot be opened', async () => {
		vi.mocked(signIn).mockResolvedValue();
		vi.mocked(goto).mockRejectedValueOnce(new Error('Not found: /settings/bogus'));
		await render(Page, pageData('env', '/settings/bogus'));

		await submit('secret');

		await vi.waitFor(() => expect(goto).toHaveBeenCalledTimes(2));
		expect(goto).toHaveBeenLastCalledWith('/', { replace: true, refreshAll: true });
		await expect.element(page.getByRole('button', { name: 'Open library' })).toBeEnabled();
	});

	it('lets her try again when no page can be opened', async () => {
		vi.mocked(signIn).mockResolvedValue();
		vi.mocked(goto).mockRejectedValue(new Error('offline'));
		await render(Page, pageData('env', '/settings'));

		await submit('secret');

		await vi.waitFor(() => expect(goto).toHaveBeenCalledTimes(2));
		await expect.element(page.getByRole('button', { name: 'Open library' })).toBeEnabled();
		await expect
			.element(page.getByRole('button', { name: 'Open library' }))
			.not.toHaveAttribute('aria-busy');
	});

	it('says a wrong password did not match and focuses the field again', async () => {
		vi.mocked(signIn).mockRejectedValue(failure(401, 'wrong_password'));
		await render(Page, pageData());

		await submit('wrong');

		await expect.element(page.getByText('That password didn’t match. Try again.')).toBeVisible();
		await expect.element(passwordField()).toHaveFocus();
		await expect.element(passwordField()).toHaveValue('wrong');
		await expect.element(passwordField()).toHaveAttribute('aria-invalid', 'true');
		expect(goto).not.toHaveBeenCalled();
	});

	it('asks her to wait after too many attempts', async () => {
		vi.mocked(signIn).mockRejectedValue(
			failure(429, 'too_many_attempts', { retry_after_seconds: 42 })
		);
		await render(Page, pageData());

		await submit('wrong');

		await expect
			.element(page.getByText('Too many attempts. Wait a minute and try again.'))
			.toBeVisible();
	});

	it('does not send an empty password', async () => {
		await render(Page, pageData());

		await page.getByRole('button', { name: 'Open library' }).click();

		expect(signIn).not.toHaveBeenCalled();
		await expect.element(passwordField()).toHaveFocus();
	});
});

describe('sign-in load', () => {
	function runLoad(search: string, sessionData: Partial<typeof session.data>) {
		session.data = {
			language: 'en',
			version: '1.0.0',
			password_required: true,
			password_source: 'env',
			signed_in: false,
			...sessionData
		};
		const url = new URL(`http://hoopshelf.test/sign-in${search}`);
		return load({ parent: () => Promise.resolve({}), url } as never);
	}

	it('keeps a path of the app as the page to open', async () => {
		await expect(runLoad('?next=/patterns/1/review', {})).resolves.toEqual({
			next: '/patterns/1/review',
			passwordSource: 'env'
		});
	});

	it('opens the library instead of a foreign address', async () => {
		await expect(runLoad('?next=//evil.example', {})).resolves.toMatchObject({ next: '/' });
		await expect(runLoad('?next=/..//evil.example', {})).resolves.toMatchObject({ next: '/' });
	});

	it('sends a browser that is signed in on', async () => {
		await expect(runLoad('?next=/settings', { signed_in: true })).rejects.toMatchObject({
			status: 307,
			location: '/settings'
		});
	});

	it('opens the library when no password is set', async () => {
		await expect(
			runLoad('?next=/settings', { password_required: false, password_source: null })
		).rejects.toMatchObject({ status: 307, location: '/' });
	});
});
