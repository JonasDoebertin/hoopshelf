import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiFailure } from '#lib/api/failure.js';
import type { AiSettings, Settings } from '#lib/api/settings.js';
import { toasts } from '#lib/stores/toasts.svelte.js';
import { AiForm, type AiFormClient, connectionTestText } from './ai-form.svelte.js';

const connected: AiSettings = {
	enabled: true,
	endpoint_url: 'https://inference.example.com/v1/chat/completions',
	api_key_set: true,
	api_key_last4: '3f9a',
	extra_params: { model: 'small' }
};

const OTHER_SERVER = 'https://other.example.org/v1/chat/completions';
const SOMETHING_WRONG = 'Something went wrong. Please try again.';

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

/** Answers like the server: what was sent replaces what was stored. */
function fakeClient(stored: AiSettings = connected, overrides: Partial<AiFormClient> = {}) {
	return {
		update: vi.fn<AiFormClient['update']>((changes) =>
			Promise.resolve(
				settingsWith({
					...stored,
					enabled: changes.enabled ?? stored.enabled,
					endpoint_url: changes.endpoint_url ?? stored.endpoint_url,
					api_key_set: changes.api_key === '' ? false : stored.api_key_set,
					api_key_last4: changes.api_key === '' ? null : stored.api_key_last4
				})
			)
		),
		test: vi.fn<AiFormClient['test']>(() =>
			Promise.resolve({ ok: true, latency_ms: 800, error_code: null, status: null })
		),
		...overrides
	};
}

const failed = new ApiFailure(undefined, 500);

afterEach(() => toasts.clear());

describe('AiForm', () => {
	it('stays switched on while it waits for an endpoint and saves something else', async () => {
		const off = { ...connected, enabled: false, endpoint_url: null, api_key_set: false };
		const form = new AiForm(off, fakeClient(off));
		await form.setEnabled(true);

		form.extraParams = '{"model": "large"}';
		await form.save();

		expect(form.enabled).toBe(true);
	});

	it('switches off on its own, whatever else she changed', async () => {
		const client = fakeClient();
		const form = new AiForm(connected, client);
		form.endpoint = 'https://inference.example.com/v2/chat/completions';
		form.extraParams = '{"model": "large"}';

		await form.setEnabled(false);

		expect(vi.mocked(client.update).mock.calls).toEqual([[{ enabled: false }]]);
		expect(form.stored.enabled).toBe(false);
	});

	it('puts the switch back and says so when switching off fails', async () => {
		const client = fakeClient(connected, { update: vi.fn(() => Promise.reject(failed)) });
		const form = new AiForm(connected, client);

		await form.setEnabled(false);

		expect(form.enabled).toBe(true);
		expect(toasts.items).toEqual([
			expect.objectContaining({ text: SOMETHING_WRONG, tone: 'danger' })
		]);
	});

	it('puts the switch back and says so when switching on fails', async () => {
		const stored = { ...connected, enabled: false };
		const client = fakeClient(stored, { update: vi.fn(() => Promise.reject(failed)) });
		const form = new AiForm(stored, client);

		await form.setEnabled(true);

		expect(client.update).toHaveBeenCalledExactlyOnceWith({ enabled: true });
		expect(form.enabled).toBe(false);
		expect(toasts.items).toEqual([
			expect.objectContaining({ text: SOMETHING_WRONG, tone: 'danger' })
		]);
	});

	it('asks for the password when a save is turned away for a sign-in', async () => {
		const signInRequired = new ApiFailure({ error: { code: 'sign_in_required', params: {} } }, 401);
		const client = fakeClient(connected, { update: vi.fn(() => Promise.reject(signInRequired)) });
		const form = new AiForm(connected, client);

		form.extraParams = '{"model": "large"}';
		await form.save();

		expect(toasts.items).toEqual([
			expect.objectContaining({ text: 'Enter the password to continue.', tone: 'danger' })
		]);
	});

	it('keeps the fields and the error when the first endpoint is refused', async () => {
		const fresh = { ...connected, enabled: false, endpoint_url: null, api_key_set: false };
		const refused = new ApiFailure({ error: { code: 'invalid_endpoint_url', params: {} } }, 422);
		const client = fakeClient(fresh, { update: vi.fn(() => Promise.reject(refused)) });
		const form = new AiForm(fresh, client);
		await form.setEnabled(true);

		form.endpoint = '127.0.0.1:8197/v1/chat/completions';
		await form.save();

		expect(client.update).toHaveBeenCalledExactlyOnceWith({
			endpoint_url: '127.0.0.1:8197/v1/chat/completions',
			enabled: true
		});
		expect(form.enabled).toBe(true);
		expect(form.endpoint).toBe('127.0.0.1:8197/v1/chat/completions');
		expect(form.errors.endpoint).toBe('Enter a URL that starts with http:// or https://.');
		expect(toasts.items).toEqual([]);
	});

	it('switches back off when the endpoint is refused while one is stored', async () => {
		const stored = { ...connected, enabled: false };
		const refused = new ApiFailure({ error: { code: 'invalid_endpoint_url', params: {} } }, 422);
		const client = fakeClient(stored, { update: vi.fn(() => Promise.reject(refused)) });
		const form = new AiForm(stored, client);
		form.endpoint = 'ftp://example.com';

		await form.setEnabled(true);

		expect(form.enabled).toBe(false);
		expect(toasts.items).toEqual([
			expect.objectContaining({
				text: 'Enter a URL that starts with http:// or https://.',
				tone: 'danger'
			})
		]);
	});

	it('keeps an endpoint on another server as a draft until she types its key', async () => {
		const client = fakeClient();
		const form = new AiForm(connected, client);

		form.endpoint = OTHER_SERVER;
		await form.save();

		expect(client.update).not.toHaveBeenCalled();
		expect(form.endpoint).toBe(OTHER_SERVER);
		expect(form.keyHint).toBe('This endpoint is on another server. Enter its API key again.');

		form.apiKey = 'sk-other-key';
		await form.save();

		expect(client.update).toHaveBeenCalledExactlyOnceWith({
			endpoint_url: OTHER_SERVER,
			api_key: 'sk-other-key'
		});
	});

	it('saves an endpoint on the same server without a key', async () => {
		const client = fakeClient();
		const form = new AiForm(connected, client);

		form.endpoint = 'https://inference.example.com/v2/chat/completions';
		await form.save();

		expect(client.update).toHaveBeenCalledExactlyOnceWith({
			endpoint_url: 'https://inference.example.com/v2/chat/completions'
		});
	});

	it('removes the stored key together with an endpoint on another server', async () => {
		const client = fakeClient();
		const form = new AiForm(connected, client);
		form.endpoint = 'http://192.168.1.20:11434/v1/chat/completions';

		await form.removeKey();

		expect(client.update).toHaveBeenCalledExactlyOnceWith({
			api_key: '',
			endpoint_url: 'http://192.168.1.20:11434/v1/chat/completions'
		});
		expect(form.stored.api_key_set).toBe(false);
		expect(form.keyHint).toBeUndefined();
		expect(form.keyPlaceholder).toBe('');
	});

	it('removes only the key while the endpoint stays', async () => {
		const client = fakeClient();
		const form = new AiForm(connected, client);

		await form.removeKey();

		expect(client.update).toHaveBeenCalledExactlyOnceWith({ api_key: '' });
	});

	it('tests the values she has not saved', async () => {
		const client = fakeClient();
		const form = new AiForm(connected, client);
		form.endpoint = OTHER_SERVER;
		form.apiKey = 'sk-other-key';

		await form.testConnection();

		expect(client.test).toHaveBeenCalledExactlyOnceWith({
			endpoint_url: OTHER_SERVER,
			api_key: 'sk-other-key',
			extra_params: { model: 'small' }
		});
		expect(client.update).not.toHaveBeenCalled();
	});

	it('clears a field error once the field is back to its stored value', async () => {
		const refused = new ApiFailure({ error: { code: 'invalid_endpoint_url', params: {} } }, 422);
		const client = fakeClient(connected, { update: vi.fn(() => Promise.reject(refused)) });
		const form = new AiForm(connected, client);

		form.endpoint = 'ftp://example.com';
		await form.save();
		expect(form.errors.endpoint).toBe('Enter a URL that starts with http:// or https://.');

		form.endpoint = connected.endpoint_url!;
		await form.save();

		expect(form.errors.endpoint).toBeUndefined();
		expect(client.update).toHaveBeenCalledOnce();
	});

	it('clears a refused key once she empties the field', async () => {
		const refused = new ApiFailure({ error: { code: 'invalid_api_key', params: {} } }, 422);
		const client = fakeClient(connected, { update: vi.fn(() => Promise.reject(refused)) });
		const form = new AiForm(connected, client);

		form.apiKey = 'sk\nbroken';
		await form.save();
		expect(form.errors.apiKey).toBeDefined();

		form.apiKey = '';
		await form.save();

		expect(form.errors.apiKey).toBeUndefined();
	});

	it('forgets a connection test once she changes what was tested', async () => {
		for (const change of [
			(form: AiForm) => (form.endpoint = OTHER_SERVER),
			(form: AiForm) => (form.apiKey = 'sk-other-key'),
			(form: AiForm) => (form.extraParams = '{}')
		]) {
			const form = new AiForm(connected, fakeClient());
			await form.testConnection();
			expect(form.testResult).not.toBeNull();

			change(form);

			expect(form.testResult).toBeNull();
			expect(form.testError).toBeNull();
		}
	});

	it('sends nothing to switch off what the server never switched on', async () => {
		const off = { ...connected, enabled: false, endpoint_url: null, api_key_set: false };
		const client = fakeClient(off);
		const form = new AiForm(off, client);

		await form.setEnabled(true);
		await form.setEnabled(false);

		expect(client.update).not.toHaveBeenCalled();
		expect(form.enabled).toBe(false);
	});

	it('keeps the switch on when she leaves while its endpoint is still being saved', async () => {
		const off = { ...connected, enabled: false, endpoint_url: null, api_key_set: false };
		let answer!: (settings: Settings) => void;
		const client = fakeClient(off, {
			update: vi.fn(() => new Promise<Settings>((resolve) => (answer = resolve)))
		});
		const form = new AiForm(off, client);
		await form.setEnabled(true);
		form.endpoint = 'http://127.0.0.1:9000/v1/chat/completions';
		const saved = form.save();

		const left = form.forgetUnsavedSwitch();
		await vi.waitFor(() => expect(client.update).toHaveBeenCalled());
		answer(settingsWith({ ...off, enabled: true, endpoint_url: form.endpoint }));
		await Promise.all([saved, left]);

		expect(client.update).toHaveBeenCalledExactlyOnceWith({
			endpoint_url: 'http://127.0.0.1:9000/v1/chat/completions',
			enabled: true
		});
		expect(form.enabled).toBe(true);
	});

	it('keeps the switch on when she switches it back on while switching off is saved', async () => {
		let answer!: (settings: Settings) => void;
		const client = fakeClient(connected);
		vi.mocked(client.update).mockImplementationOnce(
			() => new Promise<Settings>((resolve) => (answer = resolve))
		);
		const form = new AiForm(connected, client);

		const switchedOff = form.setEnabled(false);
		await vi.waitFor(() => expect(client.update).toHaveBeenCalled());
		const switchedOn = form.setEnabled(true);
		answer(settingsWith({ ...connected, enabled: false }));
		await Promise.all([switchedOff, switchedOn]);

		expect(vi.mocked(client.update).mock.calls).toEqual([
			[{ enabled: false }],
			[{ enabled: true }]
		]);
		expect(form.enabled).toBe(true);
		expect(form.stored.enabled).toBe(true);
	});

	describe('while the first switch-on is still being saved', () => {
		const off = { ...connected, enabled: false };

		/** A server that holds what it was sent; the first answer waits until `answerFirst`. */
		function slowFirstServer() {
			let held: AiSettings = off;
			let answerFirst!: () => void;
			const client = fakeClient(off, {
				update: vi.fn<AiFormClient['update']>((changes) => {
					held = { ...held, enabled: changes.enabled ?? held.enabled };
					const settings = settingsWith(held);
					if (vi.mocked(client.update).mock.calls.length > 1) return Promise.resolve(settings);
					return new Promise<Settings>((resolve) => (answerFirst = () => resolve(settings)));
				})
			});
			return { client, held: () => held, answerFirst: () => answerFirst() };
		}

		it.each([
			[3, true],
			[4, false],
			[5, true]
		])('lets the last of %i flips win on the server and in the switch', async (flips, last) => {
			const server = slowFirstServer();
			const form = new AiForm(off, server.client);

			const saves = [form.setEnabled(true)];
			await vi.waitFor(() => expect(server.client.update).toHaveBeenCalled());
			for (let flip = 2; flip <= flips; flip += 1) saves.push(form.setEnabled(flip % 2 === 1));
			server.answerFirst();
			await Promise.all(saves);

			expect(form.enabled).toBe(last);
			expect(form.stored.enabled).toBe(last);
			expect(server.held().enabled).toBe(last);
		});
	});

	it('shows the switch the way the server stored it after each save', async () => {
		const client = fakeClient(connected, {
			update: vi.fn(() => Promise.resolve(settingsWith({ ...connected, enabled: false })))
		});
		const form = new AiForm(connected, client);

		form.extraParams = '{"model": "large"}';
		await form.save();

		expect(form.enabled).toBe(false);
	});

	it('switches back off when she leaves before entering an endpoint', async () => {
		const off = { ...connected, enabled: false, endpoint_url: null, api_key_set: false };
		const form = new AiForm(off, fakeClient(off));
		await form.setEnabled(true);
		expect(form.enabled).toBe(true);

		await form.forgetUnsavedSwitch();

		expect(form.enabled).toBe(false);
	});
});

describe('AiForm.refresh', () => {
	const elsewhere: AiSettings = {
		enabled: false,
		endpoint_url: OTHER_SERVER,
		api_key_set: true,
		api_key_last4: '77aa',
		extra_params: { model: 'tiny' }
	};

	it('shows what another tab stored when she has not changed anything', async () => {
		const form = new AiForm(connected, fakeClient());

		await form.refresh(elsewhere);

		expect(form.stored).toEqual(elsewhere);
		expect(form.enabled).toBe(false);
		expect(form.endpoint).toBe(OTHER_SERVER);
		expect(JSON.parse(form.extraParams)).toEqual({ model: 'tiny' });
	});

	it('keeps the fields she is still editing', async () => {
		const form = new AiForm(connected, fakeClient());
		form.endpoint = 'https://inference.example.com/v2/chat/completions';
		form.apiKey = 'sk-typed';

		await form.refresh(elsewhere);

		expect(form.endpoint).toBe('https://inference.example.com/v2/chat/completions');
		expect(form.apiKey).toBe('sk-typed');
		expect(JSON.parse(form.extraParams)).toEqual({ model: 'tiny' });
	});

	it('keeps the endpoint she sees while she types a key for it', async () => {
		const form = new AiForm(connected, fakeClient());
		form.apiKey = 'sk-typed';

		await form.refresh(elsewhere);

		expect(form.endpoint).toBe(connected.endpoint_url);
		expect(form.apiKey).toBe('sk-typed');
	});

	it('keeps the switch on while it waits for her first endpoint', async () => {
		const off = { ...connected, enabled: false, endpoint_url: null, api_key_set: false };
		const form = new AiForm(off, fakeClient(off));
		await form.setEnabled(true);

		await form.refresh({ ...off, extra_params: { model: 'tiny' } });

		expect(form.enabled).toBe(true);
	});
});

describe('AiForm.endpointHint', () => {
	const UNENCRYPTED =
		'This address sends your API key and pattern details unencrypted. Use https:// unless the service runs in your home network.';

	it.each([
		'http://inference.example.com/v1/chat/completions',
		'http://203.0.113.7:8080/v1/chat/completions',
		'http://[2001:db8::1]/v1/chat/completions',
		'http://172.32.0.1/v1'
	])('warns that %s travels unencrypted', (endpoint) => {
		const form = new AiForm(connected, fakeClient());
		form.endpoint = endpoint;

		expect(form.endpointHint).toBe(UNENCRYPTED);
	});

	it.each([
		'https://inference.example.com/v1/chat/completions',
		'http://localhost:11434/v1/chat/completions',
		'http://127.0.0.1:8080/v1',
		'http://[::1]:8080/v1',
		'http://10.0.0.5/v1',
		'http://172.16.4.2/v1',
		'http://192.168.1.20:11434/v1/chat/completions',
		'http://169.254.10.1/v1',
		'http://[fd12:3456::1]/v1',
		'http://[fe80::1]/v1',
		'http://ollama:11434/v1',
		'http://tower.local:11434/v1',
		'not a url',
		''
	])('says nothing about %s', (endpoint) => {
		const form = new AiForm(connected, fakeClient());
		form.endpoint = endpoint;

		expect(form.endpointHint).toBeUndefined();
	});
});

describe('connectionTestText', () => {
	it('rounds a very fast answer up to a tenth of a second', () => {
		expect(connectionTestText({ ok: true, latency_ms: 20, error_code: null, status: null })).toBe(
			'Connected · answered in 0.1 s'
		);
	});
});
