import { page, userEvent } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { ApiFailure } from '#lib/api/failure.js';
import { type Settings, removePassword, setPassword } from '#lib/api/settings.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import PasswordCard from './PasswordCard.svelte';

vi.mock('#lib/api/settings.js', () => ({ setPassword: vi.fn(), removePassword: vi.fn() }));

function settingsWith(password: Settings['password']): Settings {
	return {
		preferred_format: 'EXP',
		preferred_format_choices: [],
		language: 'en',
		update_check_enabled: true,
		password,
		ai: {
			enabled: false,
			endpoint_url: null,
			api_key_set: false,
			api_key_last4: null,
			extra_params: null
		}
	};
}

const passwordLocked = new ApiFailure({ error: { code: 'password_locked', params: {} } }, 409);

describe('PasswordCard', () => {
	beforeEach(async () => {
		await page.viewport(1280, 900);
		setLocale('en');
		toasts.clear();
		vi.mocked(setPassword).mockReset();
		vi.mocked(removePassword).mockReset();
	});

	it('shows a password from the Docker setup as locked, without a field to change it', async () => {
		await render(PasswordCard, { password: { set: true, locked_by_env: true } });

		await expect
			.element(page.getByText('Set by HOOPSHELF_PASSWORD in your Docker setup. Change it there.'))
			.toBeVisible();
		const field = page.getByRole('textbox', { name: 'Password' });
		await expect.element(field).toHaveAttribute('readonly');
		await expect.element(page.getByRole('button')).not.toBeInTheDocument();
	});

	it('sets a password and clears the field', async () => {
		vi.mocked(setPassword).mockResolvedValue(settingsWith({ set: true, locked_by_env: false }));
		await render(PasswordCard, { password: { set: false, locked_by_env: false } });

		const save = page.getByRole('button', { name: 'Save' });
		await expect.element(save).toBeDisabled();
		await expect
			.element(page.getByRole('button', { name: 'Remove password' }))
			.not.toBeInTheDocument();

		const field = page.getByRole('textbox', { name: 'Password' });
		await userEvent.fill(field, 'stitches');
		await save.click();

		expect(setPassword).toHaveBeenCalledWith('stitches');
		await expect.element(field).toHaveValue('');
		await expect
			.element(page.getByText('A password is set. Save a new one to change it.'))
			.toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Remove password' })).toBeVisible();
		expect(toasts.items.map((toast) => toast.text)).toContain(
			'Password saved. Other browsers need to sign in again.'
		);
	});

	it('asks before removing a password, then removes it', async () => {
		vi.mocked(removePassword).mockResolvedValue(settingsWith({ set: false, locked_by_env: false }));
		await render(PasswordCard, { password: { set: true, locked_by_env: false } });

		await page.getByRole('button', { name: 'Remove password' }).click();

		const prompt = page.getByRole('dialog', { name: 'Remove the password?' });
		await expect
			.element(
				prompt.getByText(
					'Anyone on your network can open the library again. Other browsers are signed out.'
				)
			)
			.toBeVisible();
		expect(removePassword).not.toHaveBeenCalled();
		await prompt.getByRole('button', { name: 'Remove password' }).click();

		await expect.element(prompt).not.toBeInTheDocument();
		expect(removePassword).toHaveBeenCalledOnce();
		await expect
			.element(page.getByRole('button', { name: 'Remove password' }))
			.not.toBeInTheDocument();
		await expect
			.element(page.getByText('A password is set. Save a new one to change it.'))
			.not.toBeInTheDocument();
		expect(toasts.items.map((toast) => toast.text)).toContain(
			'Password removed. Hoopshelf no longer asks for one.'
		);
	});

	it('keeps the password when removing is cancelled', async () => {
		await render(PasswordCard, { password: { set: true, locked_by_env: false } });

		await page.getByRole('button', { name: 'Remove password' }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		expect(removePassword).not.toHaveBeenCalled();
		await expect
			.element(page.getByText('A password is set. Save a new one to change it.'))
			.toBeVisible();
	});

	it('asks in a sheet on the phone', async () => {
		await page.viewport(390, 844);
		vi.mocked(removePassword).mockResolvedValue(settingsWith({ set: false, locked_by_env: false }));
		await render(PasswordCard, { password: { set: true, locked_by_env: false } });

		await page.getByRole('button', { name: 'Remove password' }).click();
		const sheet = page.getByRole('dialog', { name: 'Remove the password?' });
		await expect.element(sheet).toHaveClass(/bottom-sheet/);
		await sheet.getByRole('button', { name: 'Remove password' }).click();

		await expect.element(sheet).not.toBeInTheDocument();
		expect(removePassword).toHaveBeenCalledOnce();
	});

	it('shows why a password could not be saved and keeps what she typed', async () => {
		vi.mocked(setPassword).mockRejectedValue(passwordLocked);
		await render(PasswordCard, { password: { set: false, locked_by_env: false } });

		const field = page.getByRole('textbox', { name: 'Password' });
		await userEvent.fill(field, 'stitches');
		await userEvent.keyboard('{Enter}');

		await expect
			.element(
				page.getByText(
					'The password is set in your Docker setup (HOOPSHELF_PASSWORD) and can’t be changed here.'
				)
			)
			.toBeVisible();
		await expect.element(field).toHaveAttribute('aria-invalid', 'true');
		await expect.element(field).toHaveValue('stitches');
	});

	it('says so when a password could not be removed', async () => {
		vi.mocked(removePassword).mockRejectedValue(new ApiFailure(undefined, null));
		await render(PasswordCard, { password: { set: true, locked_by_env: false } });

		await page.getByRole('button', { name: 'Remove password' }).click();
		await page.getByRole('dialog').getByRole('button', { name: 'Remove password' }).click();

		await expect.element(page.getByText('Something went wrong. Please try again.')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Remove password' })).toBeVisible();
	});
});
