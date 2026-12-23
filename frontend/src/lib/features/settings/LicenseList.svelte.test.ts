import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { Licenses } from '#lib/api/about.js';
import { setLocale } from '#lib/i18n/index.svelte.js';
import LicenseList from './LicenseList.svelte';

const groups: Licenses['groups'] = [
	{
		id: 'app',
		packages: [
			{ id: 1, name: 'fastapi', version: '0.168.3', license: 'MIT' },
			{ id: 2, name: 'starlette', version: '1.11.2', license: 'BSD-3-Clause' }
		]
	},
	{
		id: 'interface',
		packages: [{ id: 3, name: '@lucide/svelte', version: '1.94.0', license: 'ISC' }]
	}
];

describe('LicenseList', () => {
	beforeEach(async () => {
		await page.viewport(1280, 900);
		setLocale('en');
	});

	it('thanks the projects and names both groups', async () => {
		await render(LicenseList, { groups, headingLevel: 3 });

		await expect
			.element(page.getByText('Hoopshelf is built on these open-source projects. Thank you.'))
			.toBeVisible();
		await expect.element(page.getByRole('heading', { name: /^App/ })).toBeVisible();
		await expect.element(page.getByRole('heading', { name: /^Interface/ })).toBeVisible();
		await expect.element(page.getByText('Python packages')).toBeVisible();
		await expect.element(page.getByText('npm packages')).toBeVisible();
	});

	it('shows the name, version and license of every package and links to its text', async () => {
		await render(LicenseList, { groups, headingLevel: 3 });

		const row = page.getByRole('link', { name: /^starlette/ });
		await expect.element(row).toHaveTextContent('starlette 1.11.2 BSD-3-Clause');
		await expect.element(row).toHaveAttribute('href', '/settings/licenses/2');
	});

	it('leaves out a group without packages', async () => {
		await render(LicenseList, {
			groups: [groups[0], { id: 'interface', packages: [] }],
			headingLevel: 3
		});

		await expect.element(page.getByRole('heading', { name: /^App/ })).toBeVisible();
		await expect.element(page.getByRole('heading', { name: /^Interface/ })).not.toBeInTheDocument();
	});
});
