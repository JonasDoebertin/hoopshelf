import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { About, UpdateStatus as Status } from '#lib/api/about.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import UpdateStatus from './UpdateStatus.svelte';

const RELEASE_NOTES = 'https://github.com/JonasDoebertin/hoopshelf/releases/tag/v0.2.0';

const release: About = {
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

const developmentBuild: About = {
	...release,
	version: 'edge',
	revision: '1a2b3c4',
	is_release: false,
	release_notes_url: null
};

function statusOf(overrides: Partial<Status>): Status {
	return {
		state: 'up_to_date',
		latest_version: '0.1.0',
		latest_release_notes_url: null,
		checked_at: new Date(Date.now() - 2 * 3_600_000).toISOString(),
		...overrides
	};
}

describe('UpdateStatus', () => {
	beforeEach(async () => {
		await page.viewport(1280, 900);
		setLocale('en');
	});

	it('says the version is the latest and when it was checked', async () => {
		await render(UpdateStatus, { about: release, status: statusOf({}), onretry: vi.fn() });

		await expect.element(page.getByText('You’re on the latest version')).toBeVisible();
		await expect.element(page.getByText('Checked 2 hours ago')).toBeVisible();
	});

	it.each([
		['en', 'Checked just now'],
		['de', 'Gerade geprüft']
	])('says a check from the last minute was just now (%s)', async (locale, text) => {
		setLocale(locale);
		const justChecked = statusOf({ checked_at: new Date(Date.now() - 20_000).toISOString() });
		await render(UpdateStatus, { about: release, status: justChecked, onretry: vi.fn() });

		await expect.element(page.getByText(text)).toBeVisible();
	});

	it('announces an available update with a link to its release notes', async () => {
		await render(UpdateStatus, {
			about: release,
			status: statusOf({
				state: 'update_available',
				latest_version: '0.2.0',
				latest_release_notes_url: RELEASE_NOTES
			}),
			onretry: vi.fn()
		});

		await expect.element(page.getByText('Hoopshelf 0.2.0 is available')).toBeVisible();
		await expect
			.element(
				page.getByText('You’re on 0.1.0. Pull the new image, or use Check for Updates on Unraid.')
			)
			.toBeVisible();
		await expect
			.element(page.getByRole('link', { name: 'Release notes' }))
			.toHaveAttribute('href', RELEASE_NOTES);
	});

	it('names a development build and links to the latest release', async () => {
		await render(UpdateStatus, {
			about: developmentBuild,
			status: statusOf({
				state: 'not_a_release',
				latest_release_notes_url: 'https://github.com/JonasDoebertin/hoopshelf/releases/tag/v0.1.0'
			}),
			onretry: vi.fn()
		});

		await expect
			.element(page.getByText('Development build:', { exact: false }))
			.toHaveTextContent('Development build: edge (sha-1a2b3c4)');
		await expect
			.element(page.getByRole('link', { name: 'Latest release: 0.1.0' }))
			.toHaveAttribute('href', 'https://github.com/JonasDoebertin/hoopshelf/releases/tag/v0.1.0');
	});

	it('offers to try again when GitHub could not be reached', async () => {
		const onretry = vi.fn();
		await render(UpdateStatus, {
			about: release,
			status: statusOf({ state: 'failed', latest_version: null, checked_at: null }),
			onretry
		});

		await expect
			.element(page.getByText('Couldn’t reach GitHub to check for updates'))
			.toBeVisible();
		await page.getByRole('button', { name: 'Try again' }).click();
		expect(onretry).toHaveBeenCalledOnce();
	});

	it('says it is checking while the status is unknown', async () => {
		await render(UpdateStatus, { about: release, status: undefined, onretry: vi.fn() });

		await expect.element(page.getByText('Checking for updates…')).toBeVisible();
	});

	it('says the check is off', async () => {
		await render(UpdateStatus, {
			about: release,
			status: statusOf({ state: 'off', latest_version: null, checked_at: null }),
			onretry: vi.fn()
		});

		await expect.element(page.getByText('Update check is off')).toBeVisible();
	});

	it('words the time of the last check in German', async () => {
		setLocale('de');
		await render(UpdateStatus, { about: release, status: statusOf({}), onretry: vi.fn() });

		await expect.element(page.getByText('Geprüft vor 2 Stunden')).toBeVisible();
	});
});
