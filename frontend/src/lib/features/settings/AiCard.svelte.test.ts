import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { ApiFailure } from '#lib/api/failure.js';
import type { AiSettings, Settings } from '#lib/api/settings.js';
import { AiForm, type AiFormClient } from './ai-form.svelte.js';
import AiCard from './AiCard.svelte';

const off: AiSettings = {
	enabled: false,
	endpoint_url: null,
	api_key_set: false,
	api_key_last4: null,
	extra_params: null
};

const connected: AiSettings = {
	enabled: true,
	endpoint_url: 'https://inference.example.com/v1/chat/completions',
	api_key_set: true,
	api_key_last4: '3f9a',
	extra_params: { model: 'small' }
};

function settingsWith(ai: AiSettings): Settings {
	return {
		preferred_format: 'PES',
		preferred_format_choices: [],
		language: 'en',
		update_check_enabled: true,
		password: { set: false, locked_by_env: false },
		ai
	};
}

function fakeClient(overrides: Partial<AiFormClient> = {}) {
	return {
		update: vi.fn<AiFormClient['update']>((changes) =>
			Promise.resolve(
				settingsWith({
					...connected,
					enabled: changes.enabled ?? connected.enabled,
					endpoint_url: changes.endpoint_url ?? connected.endpoint_url
				})
			)
		),
		test: vi.fn<AiFormClient['test']>(() =>
			Promise.resolve({ ok: true, latency_ms: 800, error_code: null, status: null })
		),
		...overrides
	};
}

const toggle = () => page.getByRole('switch', { name: 'Use an AI service for suggestions' });
const endpointField = () => page.getByRole('textbox', { name: 'Endpoint URL' });
const keyField = () => page.getByLabelText('API key');
const paramsField = () => page.getByRole('textbox', { name: 'Extra request parameters (JSON)' });

describe('AiCard', () => {
	beforeEach(async () => {
		await page.viewport(1280, 900);
	});

	it('puts endpoint and key side by side on a laptop and stacks them on a tablet', async () => {
		await render(AiCard, { form: new AiForm(connected, fakeClient()) });
		const top = (field: ReturnType<typeof endpointField>) =>
			field.element().getBoundingClientRect().top;

		expect(top(keyField())).toBe(top(endpointField()));

		await page.viewport(834, 1194);
		await vi.waitFor(() => expect(top(keyField())).toBeGreaterThan(top(endpointField())));
	});

	it('hides the three fields while the switch is off', async () => {
		const client = fakeClient();
		await render(AiCard, { form: new AiForm(off, client) });

		await expect.element(page.getByRole('heading', { name: 'AI suggestions' })).toBeVisible();
		await expect.element(toggle()).not.toBeChecked();
		await expect.element(endpointField()).not.toBeInTheDocument();
		await expect.element(keyField()).not.toBeInTheDocument();
		await expect.element(paramsField()).not.toBeInTheDocument();

		await toggle().click();

		await expect.element(endpointField()).toBeVisible();
		await expect.element(keyField()).toBeVisible();
		await expect.element(paramsField()).toBeVisible();
		expect(client.update).not.toHaveBeenCalled();
	});

	it('switches on with the endpoint she enters', async () => {
		const client = fakeClient();
		await render(AiCard, { form: new AiForm(off, client) });

		await toggle().click();
		await endpointField().fill('http://127.0.0.1:9000/v1/chat/completions');
		await keyField().click();

		await expect
			.poll(() => vi.mocked(client.update).mock.calls)
			.toEqual([[{ endpoint_url: 'http://127.0.0.1:9000/v1/chat/completions', enabled: true }]]);
	});

	it('marks extra parameters that are not a JSON object at the field', async () => {
		const client = fakeClient();
		await render(AiCard, { form: new AiForm(connected, client) });

		await paramsField().fill('{"model": "small",}');
		await endpointField().click();

		await expect.element(paramsField()).toHaveAttribute('aria-invalid', 'true');
		await expect
			.element(page.getByText('This is not a JSON object. Check the brackets, quotes and commas.'))
			.toBeVisible();
		expect(client.update).not.toHaveBeenCalled();

		await paramsField().fill('["small"]');
		await endpointField().click();
		await expect.element(paramsField()).toHaveAttribute('aria-invalid', 'true');

		await paramsField().fill('{"model": "large"}');
		await endpointField().click();
		await expect.element(paramsField()).not.toHaveAttribute('aria-invalid');
		await expect
			.poll(() => vi.mocked(client.update).mock.calls)
			.toEqual([[{ extra_params: { model: 'large' } }]]);
	});

	it('tells how fast a connected service answered', async () => {
		const client = fakeClient();
		await render(AiCard, { form: new AiForm(connected, client) });

		await page.getByRole('button', { name: 'Test connection' }).click();

		await expect.element(page.getByText('Connected · answered in 0.8 s')).toBeVisible();
		expect(client.test).toHaveBeenCalledExactlyOnceWith({
			endpoint_url: connected.endpoint_url,
			extra_params: { model: 'small' }
		});
	});

	it('names a rejected key and a limit apart', async () => {
		const client = fakeClient({
			test: vi
				.fn<AiFormClient['test']>()
				.mockResolvedValueOnce({
					ok: false,
					latency_ms: null,
					error_code: 'http_error',
					status: 401
				})
				.mockResolvedValueOnce({
					ok: false,
					latency_ms: null,
					error_code: 'http_error',
					status: 429
				})
		});
		await render(AiCard, { form: new AiForm(connected, client) });
		const test = page.getByRole('button', { name: 'Test connection' });

		await test.click();
		await expect.element(page.getByText('The endpoint rejected the API key.')).toBeVisible();
		await test.click();
		await expect
			.element(page.getByText('Limit reached or too many requests. Try again later.'))
			.toBeVisible();
	});

	it('shows the stored key only while the endpoint stays on its server', async () => {
		await render(AiCard, { form: new AiForm(connected, fakeClient()) });

		await expect.element(keyField()).toHaveAttribute('placeholder', '••••3f9a');
		await expect.element(keyField()).toHaveValue('');

		await endpointField().fill('https://inference.example.com/v2/chat/completions');
		await expect.element(keyField()).toHaveAttribute('placeholder', '••••3f9a');

		await endpointField().fill('https://other.example.org/v1/chat/completions');
		await expect.element(keyField()).toHaveAttribute('placeholder', '');
		await expect
			.element(page.getByText('This endpoint is on another server. Enter its API key again.'))
			.toBeVisible();
	});

	it('sends a key only once she typed one', async () => {
		const client = fakeClient();
		await render(AiCard, { form: new AiForm(connected, client) });

		await keyField().click();
		await endpointField().click();
		expect(client.update).not.toHaveBeenCalled();

		await keyField().fill('sk-new-key-1234');
		await endpointField().click();

		await expect
			.poll(() => vi.mocked(client.update).mock.calls)
			.toEqual([[{ api_key: 'sk-new-key-1234' }]]);
		await expect.element(keyField()).toHaveValue('');
	});

	it('offers to remove a stored key and then moves focus to the key field', async () => {
		const client = fakeClient({
			update: vi.fn(() => Promise.resolve(settingsWith({ ...connected, api_key_set: false })))
		});
		await render(AiCard, { form: new AiForm(connected, client) });

		await page.getByRole('button', { name: 'Remove key' }).click();
		const prompt = page.getByRole('dialog', { name: 'Remove the API key?' });
		await expect
			.element(prompt)
			.toHaveAccessibleDescription(
				'Hoopshelf can’t show a stored key again. To use your AI service afterwards, enter the key again.'
			);
		await prompt.getByRole('button', { name: 'Remove key' }).click();

		await expect.element(prompt).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: 'Remove key' })).not.toBeInTheDocument();
		await expect.element(keyField()).toHaveFocus();
		await expect.element(keyField()).toHaveAttribute('placeholder', '');
		expect(client.update).toHaveBeenCalledExactlyOnceWith({ api_key: '' });
	});

	it('keeps the key when she cancels its removal', async () => {
		const client = fakeClient();
		await render(AiCard, { form: new AiForm(connected, client) });

		await page.getByRole('button', { name: 'Remove key' }).click();
		await page
			.getByRole('dialog', { name: 'Remove the API key?' })
			.getByRole('button', { name: 'Cancel' })
			.click();

		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: 'Remove key' })).toBeVisible();
		expect(client.update).not.toHaveBeenCalled();
	});

	it('offers no key removal without a stored key', async () => {
		await render(AiCard, {
			form: new AiForm({ ...connected, api_key_set: false, api_key_last4: null }, fakeClient())
		});

		await expect.element(keyField()).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Remove key' })).not.toBeInTheDocument();
	});

	it('keeps an endpoint on another server unsaved when she leaves the field', async () => {
		const client = fakeClient();
		await render(AiCard, { form: new AiForm(connected, client) });

		await endpointField().fill('https://other.example.org/v1/chat/completions');
		await paramsField().click();

		await expect
			.element(page.getByText('This endpoint is on another server. Enter its API key again.'))
			.toBeVisible();
		expect(client.update).not.toHaveBeenCalled();
	});

	it('shows a refused endpoint at its field', async () => {
		const refused = new ApiFailure({ error: { code: 'invalid_endpoint_url', params: {} } }, 422);
		const client = fakeClient({ update: vi.fn(() => Promise.reject(refused)) });
		await render(AiCard, { form: new AiForm(connected, client) });

		await endpointField().fill('ftp://example.com');
		await keyField().click();

		await expect.element(endpointField()).toHaveAttribute('aria-invalid', 'true');
		await expect
			.element(page.getByText('Enter a URL that starts with http:// or https://.'))
			.toBeVisible();
	});

	it('warns at the endpoint when it would travel unencrypted', async () => {
		await render(AiCard, { form: new AiForm(connected, fakeClient()) });
		const warning = page.getByText(
			'This address sends your API key and pattern details unencrypted.',
			{ exact: false }
		);

		await endpointField().fill('http://inference.example.com/v1/chat/completions');
		await expect.element(warning).toBeVisible();
		await expect.element(endpointField()).toHaveAccessibleDescription(/unencrypted/);

		await endpointField().fill('http://192.168.1.20:11434/v1/chat/completions');
		await expect.element(warning).not.toBeInTheDocument();
	});

	it('keeps the fields and the refused endpoint during the first setup', async () => {
		const refused = new ApiFailure({ error: { code: 'invalid_endpoint_url', params: {} } }, 422);
		const client = fakeClient({ update: vi.fn(() => Promise.reject(refused)) });
		await render(AiCard, { form: new AiForm(off, client) });

		await toggle().click();
		await endpointField().fill('127.0.0.1:8197/v1/chat/completions');
		await keyField().click();

		await expect.element(toggle()).toBeChecked();
		await expect.element(endpointField()).toHaveValue('127.0.0.1:8197/v1/chat/completions');
		await expect.element(endpointField()).toHaveAttribute('aria-invalid', 'true');
		await expect
			.element(page.getByText('Enter a URL that starts with http:// or https://.'))
			.toBeVisible();
	});
});
