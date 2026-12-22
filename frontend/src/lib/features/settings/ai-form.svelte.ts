import { errorMessage } from '#lib/api/errors.js';
import { ApiFailure } from '#lib/api/failure.js';
import {
	type AiChanges,
	type AiConnectionTest,
	type AiSettings,
	type Settings,
	testAiConnection,
	updateSettings
} from '#lib/api/settings.js';
import { intlLocale, t } from '#lib/i18n/index.svelte.js';
import { toasts } from '#lib/stores/toasts.svelte.js';

export type AiFormClient = {
	update: (ai: AiChanges) => Promise<Settings>;
	test: (ai: AiChanges) => Promise<AiConnectionTest>;
};

const defaultClient: AiFormClient = {
	update: (ai) => updateSettings({ ai }),
	test: testAiConnection
};

const KEY_HINT_MASK = '••••';
const MILLISECONDS_PER_SECOND = 1000;

type Field = 'endpoint' | 'apiKey' | 'extraParams';
type ExtraParams = Record<string, unknown>;

const FIELD_OF_ERROR: Record<string, Field> = {
	invalid_endpoint_url: 'endpoint',
	ai_endpoint_required: 'endpoint',
	invalid_api_key: 'apiKey',
	invalid_extra_params: 'extraParams'
};

/** Scheme, host and port, the way the server binds a stored key to its endpoint. */
function originOf(url: string): string | null {
	try {
		return new URL(url.trim()).origin;
	} catch {
		return null;
	}
}

function paramsText(params: ExtraParams | null): string {
	return params ? JSON.stringify(params, null, 2) : '';
}

/** The extra parameters she typed; `undefined` when they are not a JSON object. */
function parseParams(text: string): ExtraParams | null | undefined {
	if (!text.trim()) return null;
	try {
		const value: unknown = JSON.parse(text);
		return value !== null && typeof value === 'object' && !Array.isArray(value)
			? (value as ExtraParams)
			: undefined;
	} catch {
		return undefined;
	}
}

export function connectionTestText(result: AiConnectionTest): string {
	if (result.ok) {
		const seconds = new Intl.NumberFormat(intlLocale(), {
			minimumFractionDigits: 1,
			maximumFractionDigits: 1
		}).format((result.latency_ms ?? 0) / MILLISECONDS_PER_SECOND);
		return t('settings.ai.connected', { seconds });
	}
	switch (result.error_code) {
		case 'unreachable':
			return t('settings.ai.failed.unreachable');
		case 'timeout':
			return t('settings.ai.failed.timeout');
		case 'invalid_response':
			return t('settings.ai.failed.invalidResponse');
	}
	if (result.status === 401 || result.status === 403) return t('settings.ai.failed.keyRejected');
	if (result.status === 429) return t('settings.ai.failed.limit');
	return t('settings.ai.failed.http', { status: result.status ?? '?' });
}

/**
 * The AI settings as she edits them. Each change is stored when she leaves its field, the way
 * every other setting is stored at once; the switch alone waits for an endpoint to switch on.
 */
export class AiForm {
	stored = $state() as AiSettings;
	enabled = $state(false);
	endpoint = $state('');
	apiKey = $state('');
	extraParams = $state('');
	errors = $state<Partial<Record<Field, string>>>({});
	/** The last save moved the endpoint to another server, which dropped the stored key. */
	keyDropped = $state(false);
	testing = $state(false);
	testResult = $state<AiConnectionTest | null>(null);
	testError = $state<string | null>(null);

	#client: AiFormClient;
	#saving: Promise<void> = Promise.resolve();

	constructor(stored: AiSettings, client: AiFormClient = defaultClient) {
		this.#client = client;
		this.stored = stored;
		this.enabled = stored.enabled;
		this.endpoint = stored.endpoint_url ?? '';
		this.extraParams = paramsText(stored.extra_params);
	}

	/** The endpoint she typed is on another server than the one the stored key belongs to. */
	get movesKey(): boolean {
		if (!this.stored.api_key_set || !this.endpoint.trim()) return false;
		const typed = originOf(this.endpoint);
		return typed !== null && typed !== originOf(this.stored.endpoint_url ?? '');
	}

	get keyPlaceholder(): string {
		if (!this.stored.api_key_set || this.movesKey) return '';
		return KEY_HINT_MASK + (this.stored.api_key_last4 ?? '');
	}

	get keyHint(): string | undefined {
		return (this.movesKey || this.keyDropped) && !this.apiKey.trim()
			? t('settings.ai.keyAgain')
			: undefined;
	}

	setEnabled(enabled: boolean): Promise<void> {
		this.enabled = enabled;
		return this.save();
	}

	/** Marks extra parameters that are not a JSON object as she leaves the field. */
	checkExtraParams(): boolean {
		const valid = parseParams(this.extraParams) !== undefined;
		this.#setError('extraParams', valid ? undefined : t('settings.ai.invalidJson'));
		return valid;
	}

	/** Stores whatever differs from the stored settings; one save runs after the other. */
	save(): Promise<void> {
		this.#saving = this.#saving.then(() => this.#saveChanges());
		return this.#saving;
	}

	async testConnection(): Promise<void> {
		if (!this.checkExtraParams()) return;
		this.testing = true;
		this.testResult = null;
		this.testError = null;
		try {
			this.testResult = await this.#client.test(this.#typedFields());
		} catch (error) {
			const body = error instanceof ApiFailure ? error.body : undefined;
			const field = body && FIELD_OF_ERROR[body.error.code];
			if (field) this.#setError(field, errorMessage(body));
			else this.testError = errorMessage(body);
		} finally {
			this.testing = false;
		}
	}

	/** What she typed, for a test: fields left empty fall back to the stored ones. */
	#typedFields(): AiChanges {
		const fields: AiChanges = {};
		if (this.endpoint.trim()) fields.endpoint_url = this.endpoint.trim();
		if (this.apiKey.trim()) fields.api_key = this.apiKey.trim();
		const params = parseParams(this.extraParams);
		if (params !== undefined) fields.extra_params = params ?? '';
		return fields;
	}

	#changes(): AiChanges {
		const changes: AiChanges = {};
		const endpoint = this.endpoint.trim();
		if (endpoint !== (this.stored.endpoint_url ?? '')) changes.endpoint_url = endpoint;
		if (this.apiKey.trim()) changes.api_key = this.apiKey.trim();
		const params = parseParams(this.extraParams);
		if (
			params !== undefined &&
			JSON.stringify(params) !== JSON.stringify(this.stored.extra_params)
		) {
			changes.extra_params = params ?? '';
		}
		// Switched on, AI needs an endpoint; until she enters one, the switch only shows the fields.
		if (this.enabled !== this.stored.enabled && (!this.enabled || endpoint)) {
			changes.enabled = this.enabled;
		}
		return changes;
	}

	async #saveChanges(): Promise<void> {
		const changes = this.#changes();
		if (Object.keys(changes).length === 0) return;
		const hadKey = this.stored.api_key_set;
		try {
			const { ai } = await this.#client.update(changes);
			this.stored = ai;
			this.keyDropped = hadKey && !ai.api_key_set && changes.api_key === undefined;
			if (changes.api_key !== undefined && this.apiKey.trim() === changes.api_key) {
				this.apiKey = '';
			}
			if ('endpoint_url' in changes || 'enabled' in changes) this.#setError('endpoint', undefined);
			if ('api_key' in changes) this.#setError('apiKey', undefined);
			if ('extra_params' in changes) this.#setError('extraParams', undefined);
		} catch (error) {
			const body = error instanceof ApiFailure ? error.body : undefined;
			const field = body && FIELD_OF_ERROR[body.error.code];
			if (field) this.#setError(field, errorMessage(body));
			else if (!(error instanceof ApiFailure && error.body?.error.code === 'sign_in_required')) {
				toasts.show(errorMessage(body), { tone: 'danger' });
			}
		}
	}

	#setError(field: Field, message: string | undefined): void {
		this.errors = { ...this.errors, [field]: message };
	}
}
