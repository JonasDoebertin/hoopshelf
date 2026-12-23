import { errorMessage } from '#lib/api/errors.js';
import { ApiFailure, isSignInRequired } from '#lib/api/failure.js';
import {
	type AiChanges,
	type AiConnectionTest,
	type AiSettings,
	type Settings,
	testAiConnection,
	updateSettings
} from '#lib/api/settings.js';
import { formatNumber } from '#lib/format/format.js';
import { t } from '#lib/i18n/index.svelte.js';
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
/** A local service can answer faster than one decimal shows; it still took some time. */
const SHORTEST_SHOWN_LATENCY_MS = 100;

type Field = 'endpoint' | 'apiKey' | 'extraParams';
type ExtraParams = Record<string, unknown>;

const FIELD_OF_ERROR: Record<string, Field> = {
	invalid_endpoint_url: 'endpoint',
	ai_endpoint_required: 'endpoint',
	invalid_api_key: 'apiKey',
	invalid_extra_params: 'extraParams'
};

/**
 * Scheme, host and port, the way the server binds a stored key to its endpoint. Anything but a
 * web address has none: the server refuses it as an endpoint anyway.
 */
function originOf(url: string): string | null {
	try {
		const parsed = new URL(url.trim());
		return parsed.protocol === 'http:' || parsed.protocol === 'https:' ? parsed.origin : null;
	} catch {
		return null;
	}
}

/** A plain http:// endpoint beyond the home network sends the key and the prompt in the clear. */
function isUnencryptedBeyondHome(url: string): boolean {
	try {
		const parsed = new URL(url.trim());
		return parsed.protocol === 'http:' && !isLocalHost(parsed.hostname);
	} catch {
		return false;
	}
}

const IPV4_ADDRESS = /^(\d+)\.(\d+)\.(\d+)\.(\d+)$/;

/** Only this machine or the home network can reach the host, so plain http:// stays there. */
function isLocalHost(hostname: string): boolean {
	if (hostname.startsWith('[')) return isLocalIpv6(hostname.slice(1, -1));
	const ipv4 = IPV4_ADDRESS.exec(hostname);
	if (ipv4) return isLocalIpv4(Number(ipv4[1]), Number(ipv4[2]));
	return (
		!hostname.includes('.') ||
		hostname === 'localhost' ||
		hostname.endsWith('.localhost') ||
		hostname.endsWith('.local')
	);
}

function isLocalIpv4(first: number, second: number): boolean {
	return (
		first === 127 ||
		first === 10 ||
		(first === 172 && second >= 16 && second <= 31) ||
		(first === 192 && second === 168) ||
		(first === 169 && second === 254)
	);
}

function isLocalIpv6(address: string): boolean {
	const firstGroup = Number.parseInt(address.split(':')[0] || '0', 16);
	const uniqueLocal = (firstGroup & 0xfe00) === 0xfc00;
	const linkLocal = (firstGroup & 0xffc0) === 0xfe80;
	return address === '::1' || uniqueLocal || linkLocal;
}

function failureBody(error: unknown) {
	return error instanceof ApiFailure ? error.body : undefined;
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

function sameParams(params: ExtraParams | null | undefined, stored: ExtraParams | null): boolean {
	return params !== undefined && JSON.stringify(params) === JSON.stringify(stored);
}

export function connectionTestText(result: AiConnectionTest): string {
	if (result.ok) {
		const latencyMs = Math.max(result.latency_ms ?? 0, SHORTEST_SHOWN_LATENCY_MS);
		const seconds = formatNumber(latencyMs / MILLISECONDS_PER_SECOND, 1);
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
 * every other setting is stored at once. The switch waits for an endpoint to switch on, and an
 * endpoint on another server waits for its key, since the stored key belongs to its server.
 */
export class AiForm {
	stored = $state() as AiSettings;
	enabled = $state(false);
	errors = $state<Partial<Record<Field, string>>>({});
	testing = $state(false);
	testResult = $state<AiConnectionTest | null>(null);
	testError = $state<string | null>(null);

	#endpoint = $state('');
	#apiKey = $state('');
	#extraParams = $state('');
	#client: AiFormClient;
	#saving: Promise<void> = Promise.resolve();
	/** Counts her flips of the switch, so an answer to an older one cannot undo a newer one. */
	#switchFlips = 0;

	constructor(stored: AiSettings, client: AiFormClient = defaultClient) {
		this.#client = client;
		this.stored = stored;
		this.enabled = stored.enabled;
		this.#endpoint = stored.endpoint_url ?? '';
		this.#extraParams = paramsText(stored.extra_params);
	}

	get endpoint(): string {
		return this.#endpoint;
	}

	set endpoint(value: string) {
		this.#endpoint = value;
		this.#forgetTest();
	}

	get apiKey(): string {
		return this.#apiKey;
	}

	set apiKey(value: string) {
		this.#apiKey = value;
		this.#forgetTest();
	}

	get extraParams(): string {
		return this.#extraParams;
	}

	set extraParams(value: string) {
		this.#extraParams = value;
		this.#forgetTest();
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

	get endpointHint(): string | undefined {
		return isUnencryptedBeyondHome(this.endpoint) ? t('settings.ai.unencrypted') : undefined;
	}

	get keyHint(): string | undefined {
		return this.movesKey && !this.apiKey.trim() ? t('settings.ai.keyAgain') : undefined;
	}

	/** Switching off goes out on its own, so nothing else she typed can keep it from the server. */
	setEnabled(enabled: boolean): Promise<void> {
		this.enabled = enabled;
		this.#switchFlips += 1;
		if (!enabled) {
			const flips = this.#switchFlips;
			// A later flip may have switched it back on by the time this step runs.
			return this.#queue(async () => {
				if (!this.enabled && this.stored.enabled) await this.#send({ enabled: false }, flips);
			});
		}
		return this.save();
	}

	/**
	 * Switched on but never stored, as when she leaves before entering an endpoint. Waits for the
	 * saves still on their way, since one of them may switch it on.
	 */
	forgetUnsavedSwitch(): Promise<void> {
		return this.#queue(() => {
			this.enabled = this.stored.enabled;
		});
	}

	/**
	 * Takes in what another tab stored, after the saves on their way. A field she changed and has
	 * not stored yet keeps what she typed, and so do the endpoint while she types a key and a
	 * switch that waits for its first endpoint.
	 */
	refresh(next: AiSettings): Promise<void> {
		return this.#queue(() => {
			const previous = this.stored;
			this.stored = next;
			if (this.enabled === previous.enabled) this.enabled = next.enabled;
			// A key she is typing belongs to the endpoint she sees, so that endpoint stays too.
			const endpointKept =
				this.endpoint.trim() === (previous.endpoint_url ?? '') && !this.apiKey.trim();
			if (endpointKept && next.endpoint_url !== previous.endpoint_url) {
				this.endpoint = next.endpoint_url ?? '';
			}
			const paramsKept = sameParams(parseParams(this.extraParams), previous.extra_params);
			if (paramsKept && !sameParams(next.extra_params, previous.extra_params)) {
				this.extraParams = paramsText(next.extra_params);
			}
		});
	}

	/** Marks extra parameters that are not a JSON object as she leaves the field. */
	checkExtraParams(): boolean {
		const valid = parseParams(this.extraParams) !== undefined;
		this.#setError('extraParams', valid ? undefined : t('settings.ai.invalidJson'));
		return valid;
	}

	/** Stores whatever differs from the stored settings; one save runs after the other. */
	save(): Promise<void> {
		const flips = this.#switchFlips;
		return this.#queue(async () => {
			this.#clearSettledErrors();
			const changes = this.#changes();
			if (Object.keys(changes).length > 0) await this.#send(changes, flips);
		});
	}

	/** Without its key, the endpoint may move to any server, such as a local one without a key. */
	removeKey(): Promise<void> {
		const flips = this.#switchFlips;
		return this.#queue(() => {
			const changes: AiChanges = { api_key: '' };
			const endpoint = this.endpoint.trim();
			if (endpoint && endpoint !== this.stored.endpoint_url) changes.endpoint_url = endpoint;
			return this.#send(changes, flips);
		});
	}

	async testConnection(): Promise<void> {
		if (!this.checkExtraParams()) return;
		this.testing = true;
		this.#forgetTest();
		try {
			this.testResult = await this.#client.test(this.#typedFields());
		} catch (error) {
			this.#showFailure(error, (message) => (this.testError = message));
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
		const key = this.apiKey.trim();
		if (endpoint !== (this.stored.endpoint_url ?? '') && (key || !this.movesKey)) {
			changes.endpoint_url = endpoint;
		}
		if (key) changes.api_key = key;
		const params = parseParams(this.extraParams);
		if (
			params !== undefined &&
			JSON.stringify(params) !== JSON.stringify(this.stored.extra_params)
		) {
			changes.extra_params = params ?? '';
		}
		// Switched on, AI needs an endpoint; until she enters one, the switch only shows the fields.
		const endpointAfter = changes.endpoint_url ?? this.stored.endpoint_url;
		if (this.enabled && !this.stored.enabled && endpointAfter) changes.enabled = true;
		return changes;
	}

	/**
	 * `flipsQueued` counts the flips of the switch when this save was queued: a flip she made
	 * since waits in the queue and is stored after this answer, so the answer must not undo it.
	 */
	async #send(changes: AiChanges, flipsQueued: number): Promise<void> {
		const flippedSince = () => this.#switchFlips !== flipsQueued;
		try {
			const { ai } = await this.#client.update(changes);
			this.stored = ai;
			if (!flippedSince()) this.enabled = this.#shownSwitch(ai);
			if (changes.api_key && this.apiKey.trim() === changes.api_key) this.apiKey = '';
			if ('endpoint_url' in changes || 'enabled' in changes) this.#setError('endpoint', undefined);
			if ('api_key' in changes) this.#setError('apiKey', undefined);
			if ('extra_params' in changes) this.#setError('extraParams', undefined);
		} catch (error) {
			const atField = this.#showFailure(error, (message) =>
				toasts.show(message, { tone: 'danger' })
			);
			// The switch must never show a state the server does not hold, except that it may wait
			// for a first endpoint the way it does after a save that went through.
			if ('enabled' in changes && !flippedSince()) {
				this.enabled = this.#shownSwitch(this.stored);
				if (atField && !this.enabled) {
					toasts.show(errorMessage(failureBody(error)), { tone: 'danger' });
				}
			}
		}
	}

	/**
	 * The switch shows what the server holds; only while no endpoint is stored may it stay on
	 * alone, to show the fields she needs to switch on.
	 */
	#shownSwitch(stored: AiSettings): boolean {
		return stored.enabled || (this.enabled && !stored.endpoint_url);
	}

	/**
	 * A refusal of one field shows at the field, an ended session in a toast like everywhere
	 * else, and anything else goes to `elsewhere`. Answers whether it showed at a field.
	 */
	#showFailure(error: unknown, elsewhere: (message: string) => void): boolean {
		const body = failureBody(error);
		const field = body && FIELD_OF_ERROR[body.error.code];
		if (field) this.#setError(field, errorMessage(body));
		else if (isSignInRequired(error)) toasts.show(errorMessage(body), { tone: 'danger' });
		else elsewhere(errorMessage(body));
		return Boolean(field);
	}

	/** A field she put back the way it is stored no longer has anything wrong with it. */
	#clearSettledErrors(): void {
		if (this.endpoint.trim() === (this.stored.endpoint_url ?? '')) {
			this.#setError('endpoint', undefined);
		}
		if (!this.apiKey.trim()) this.#setError('apiKey', undefined);
		const params = parseParams(this.extraParams);
		if (
			params !== undefined &&
			JSON.stringify(params) === JSON.stringify(this.stored.extra_params)
		) {
			this.#setError('extraParams', undefined);
		}
	}

	#queue(step: () => Promise<void> | void): Promise<void> {
		this.#saving = this.#saving.then(step);
		return this.#saving;
	}

	#forgetTest(): void {
		this.testResult = null;
		this.testError = null;
	}

	#setError(field: Field, message: string | undefined): void {
		this.errors = { ...this.errors, [field]: message };
	}
}
