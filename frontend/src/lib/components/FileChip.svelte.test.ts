import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import FileChip from './FileChip.svelte';

describe('FileChip', () => {
	it('names the preferred format', async () => {
		await render(FileChip, { format: 'PES', state: 'preferred', fileName: 'Schul_ABC_A.pes' });

		await expect
			.element(page.getByRole('button', { name: 'PES, preferred format: Schul_ABC_A.pes' }))
			.toBeVisible();
	});

	it('names another present format by its file', async () => {
		await render(FileChip, { format: 'EXP', state: 'default', fileName: 'Schul_ABC_A.exp' });

		await expect.element(page.getByRole('button', { name: 'EXP: Schul_ABC_A.exp' })).toBeVisible();
	});

	it('says that an expected format is missing', async () => {
		await render(FileChip, { format: 'PES', state: 'missing' });

		const chip = page.getByRole('img', { name: 'PES missing' });
		await expect.element(chip).toBeVisible();
		await expect.element(chip).toHaveTextContent('PES');
		await expect.element(page.getByRole('button')).not.toBeInTheDocument();
	});

	it('says that the lone file of a design needs a look', async () => {
		await render(FileChip, { format: 'PES', state: 'flagged', fileName: 'ABC_O.pes' });

		await expect
			.element(page.getByRole('button', { name: 'PES, needs a look: ABC_O.pes' }))
			.toBeVisible();
	});

	it('counts a doubled format', async () => {
		await render(FileChip, { format: 'PES', state: 'flagged', count: 2 });

		const chip = page.getByRole('button', { name: 'PES ×2, needs a look' });
		await expect.element(chip).toHaveTextContent('PES ×2');
	});

	it('shows that its menu is open and keeps the name of its own state', async () => {
		await render(FileChip, {
			format: 'PES',
			state: 'flagged',
			open: true,
			fileName: 'ABC_O.pes',
			'aria-expanded': true
		});

		const chip = page.getByRole('button', {
			name: 'PES, needs a look: ABC_O.pes',
			expanded: true
		});
		await expect.element(chip).toHaveClass('open');
	});
});
