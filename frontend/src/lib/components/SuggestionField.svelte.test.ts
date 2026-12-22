import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import SuggestionField from './SuggestionField.svelte';

function handlers() {
	return { onaccept: vi.fn(), ondismiss: vi.fn(), onundo: vi.fn() };
}

describe('SuggestionField', () => {
	it('offers a pending suggestion with both actions', async () => {
		const actions = handlers();
		await render(SuggestionField, { value: 'Autumn Leaves Set', state: 'pending', ...actions });

		await expect.element(page.getByText('Suggested', { exact: true })).toBeVisible();
		await expect.element(page.getByText('Autumn Leaves Set')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Dismiss' })).toBeVisible();
		await page.getByRole('button', { name: 'Accept' }).click();

		expect(actions.onaccept).toHaveBeenCalledOnce();
		expect(actions.ondismiss).not.toHaveBeenCalled();
	});

	it('groups its buttons under the suggested value', async () => {
		const actions = handlers();
		await render(SuggestionField, { value: 'Seasons', state: 'pending', ...actions });

		await page
			.getByRole('group', { name: 'Suggested Seasons' })
			.getByRole('button', { name: 'Dismiss' })
			.click();

		expect(actions.ondismiss).toHaveBeenCalledOnce();
	});

	it('offers an undo once accepted', async () => {
		const actions = handlers();
		const screen = await render(SuggestionField, {
			value: 'Autumn Leaves Set',
			state: 'accepted',
			...actions
		});

		const undo = page.getByRole('button', { name: 'Undo' });
		await expect.element(undo).toHaveAccessibleDescription('Suggestion accepted ·');
		expect(screen.container.textContent).toContain('Suggestion accepted · Undo');
		expect(screen.container.textContent).not.toContain('Autumn Leaves Set');
		await undo.click();

		expect(actions.onundo).toHaveBeenCalledOnce();
	});

	it('keeps the buttons from a second click while a change is stored', async () => {
		await render(SuggestionField, {
			value: 'Autumn Leaves Set',
			state: 'pending',
			busy: true,
			...handlers()
		});

		await expect.element(page.getByRole('button', { name: 'Accept' })).toBeDisabled();
		await expect.element(page.getByRole('button', { name: 'Dismiss' })).toBeDisabled();
	});
});
