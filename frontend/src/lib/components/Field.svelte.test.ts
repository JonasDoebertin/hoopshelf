import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Field from './Field.svelte';

describe('Field', () => {
	it('links its label and helper text to the input', async () => {
		await render(Field, { label: 'Title', hint: 'Shown on the pattern card.' });

		const input = page.getByLabelText('Title');
		await expect.element(input).toBeVisible();
		await expect.element(input).toHaveAccessibleDescription('Shown on the pattern card.');
	});

	it('marks the input invalid and describes it with the error', async () => {
		await render(Field, { label: 'Title', hint: 'Helper text', error: 'Enter a title.' });

		const input = page.getByLabelText('Title');
		await expect.element(input).toHaveAttribute('aria-invalid', 'true');
		await expect.element(input).toHaveAccessibleDescription('Enter a title.');
	});

	it('names a search field by its label', async () => {
		await render(Field, { label: 'Search', kind: 'search' });

		await expect.element(page.getByRole('searchbox', { name: 'Search' })).toBeVisible();
	});

	it('reveals a password on request', async () => {
		await render(Field, { label: 'Password', kind: 'password', value: 'secret' });

		const input = page.getByLabelText('Password', { exact: true });
		await expect.element(input).toHaveAttribute('type', 'password');
		await page.getByRole('button', { name: 'Show password' }).click();
		await expect.element(input).toHaveAttribute('type', 'text');
		await expect.element(page.getByRole('button', { name: 'Hide password' })).toBeVisible();
	});

	it('shows a locked value as read-only text', async () => {
		await render(Field, {
			label: 'Password',
			kind: 'password',
			locked: true,
			value: 'Set by HOOPSHELF_PASSWORD'
		});

		const input = page.getByLabelText('Password', { exact: true });
		await expect.element(input).toHaveAttribute('readonly');
		await expect.element(input).toHaveAttribute('type', 'text');
		await expect
			.element(page.getByRole('button', { name: 'Show password' }))
			.not.toBeInTheDocument();
	});
});
