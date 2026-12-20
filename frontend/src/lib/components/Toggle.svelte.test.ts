import { page, userEvent } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Toggle from './Toggle.svelte';

describe('Toggle', () => {
	it('is a switch named by its label that toggles on click', async () => {
		const onchange = vi.fn();
		await render(Toggle, { label: 'AI suggestions', onchange });

		const toggle = page.getByRole('switch', { name: 'AI suggestions' });
		await expect.element(toggle).not.toBeChecked();
		await page.getByText('AI suggestions').click();

		await expect.element(toggle).toBeChecked();
		expect(onchange).toHaveBeenCalledWith(true);
	});

	it('toggles with the space key', async () => {
		await render(Toggle, { label: 'AI suggestions', checked: true });

		const toggle = page.getByRole('switch', { name: 'AI suggestions' });
		(toggle.element() as HTMLElement).focus();
		await userEvent.keyboard(' ');

		await expect.element(toggle).not.toBeChecked();
	});

	it('keeps its accessible name when the label is hidden', async () => {
		await render(Toggle, { label: 'Notifications', hideLabel: true });

		await expect.element(page.getByRole('switch', { name: 'Notifications' })).toBeVisible();
	});
});
