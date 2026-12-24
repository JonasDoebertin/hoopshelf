import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { type About, getUpdateStatus } from '#lib/api/about.js';
import { type Settings, updateSettings } from '#lib/api/settings.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import AboutCard from './AboutCard.svelte';

vi.mock('#lib/api/about.js', () => ({ getUpdateStatus: vi.fn() }));
vi.mock('#lib/api/settings.js', () => ({ updateSettings: vi.fn() }));

const about: About = {
	version: '0.1.0',
	revision: null,
	is_release: true,
	maker_name: 'Jonas Döbertin',
	maker_url: 'https://dieserjonas.dev/',
	repository_url: 'https://github.com/JonasDoebertin/hoopshelf',
	release_notes_url: 'https://github.com/JonasDoebertin/hoopshelf/releases/tag/v0.1.0',
	license: 'MIT',
	library_count: 84
};

const upToDate = {
	state: 'up_to_date' as const,
	latest_version: '0.1.0',
	latest_release_notes_url: null,
	checked_at: new Date().toISOString()
};

describe('AboutCard', () => {
	beforeEach(async () => {
		await page.viewport(1280, 900);
		setLocale('en');
		vi.mocked(getUpdateStatus).mockReset().mockResolvedValue(upToDate);
		vi.mocked(updateSettings).mockReset();
	});

	it('links the maker, the source code and the license', async () => {
		await render(AboutCard, { about, updateCheckEnabled: true });

		await expect
			.element(page.getByRole('link', { name: 'Jonas Döbertin' }))
			.toHaveAttribute('href', 'https://dieserjonas.dev/');
		await expect
			.element(page.getByRole('link', { name: 'github.com/JonasDoebertin/hoopshelf' }))
			.toHaveAttribute('href', 'https://github.com/JonasDoebertin/hoopshelf');
		await expect
			.element(page.getByRole('link', { name: 'MIT' }))
			.toHaveAttribute('href', '/settings/licenses/0');
	});

	it('counts the open-source libraries', async () => {
		await render(AboutCard, { about, updateCheckEnabled: true });

		const row = page.getByRole('link', { name: /Open-source libraries/ });
		await expect.element(row).toHaveTextContent('Open-source libraries 84 libraries');
		await expect.element(row).toHaveAttribute('href', '/settings/licenses');
	});

	it('loads the update status when it opens', async () => {
		await render(AboutCard, { about, updateCheckEnabled: true });

		await expect.element(page.getByText('You’re on the latest version')).toBeVisible();
		expect(getUpdateStatus).toHaveBeenCalledOnce();
	});

	it('switches the update check off without asking for the status again', async () => {
		vi.mocked(updateSettings).mockResolvedValue({ update_check_enabled: false } as Settings);
		await render(AboutCard, { about, updateCheckEnabled: true });
		await expect.element(page.getByText('You’re on the latest version')).toBeVisible();

		await page.getByRole('switch', { name: 'Check for updates' }).click();

		await expect.element(page.getByText('Update check is off')).toBeVisible();
		expect(updateSettings).toHaveBeenCalledWith({ update_check_enabled: false });
		expect(getUpdateStatus).toHaveBeenCalledOnce();
	});

	it('asks for the status once the check is switched on', async () => {
		vi.mocked(updateSettings).mockResolvedValue({ update_check_enabled: true } as Settings);
		await render(AboutCard, { about, updateCheckEnabled: false });
		await expect.element(page.getByText('Update check is off')).toBeVisible();
		expect(getUpdateStatus).not.toHaveBeenCalled();

		await page.getByRole('switch', { name: 'Check for updates' }).click();

		await expect.element(page.getByText('You’re on the latest version')).toBeVisible();
		expect(getUpdateStatus).toHaveBeenCalledOnce();
	});

	it('follows the check switched on and off in another tab', async () => {
		const card = await render(AboutCard, { about, updateCheckEnabled: false });
		await expect.element(page.getByText('Update check is off')).toBeVisible();

		await card.rerender({ updateCheckEnabled: true });
		await expect.element(page.getByText('You’re on the latest version')).toBeVisible();
		await card.rerender({ updateCheckEnabled: false });

		await expect.element(page.getByText('Update check is off')).toBeVisible();
		expect(getUpdateStatus).toHaveBeenCalledOnce();
		expect(updateSettings).not.toHaveBeenCalled();
	});

	it('asks GitHub again when trying again after a failure', async () => {
		vi.mocked(getUpdateStatus).mockResolvedValueOnce({
			state: 'failed',
			latest_version: null,
			latest_release_notes_url: null,
			checked_at: null
		});
		await render(AboutCard, { about, updateCheckEnabled: true });

		await page.getByRole('button', { name: 'Try again' }).click();

		await expect.element(page.getByText('You’re on the latest version')).toBeVisible();
		expect(getUpdateStatus).toHaveBeenLastCalledWith({ refresh: true });
	});
});
