import { t } from '#lib/i18n/index.svelte.js';
import type { components } from './schema.js';

type ErrorOut = components['schemas']['ErrorOut'];

const UNKNOWN_ERROR_KEY = 'error.unknown';

function interpolatableParams(
	params: ErrorOut['error']['params']
): Record<string, string | number> {
	return Object.fromEntries(
		Object.entries(params).filter(
			(entry): entry is [string, string | number] =>
				typeof entry[1] === 'string' || typeof entry[1] === 'number'
		)
	);
}

export function errorMessage(error: ErrorOut | undefined): string {
	if (!error) {
		return t(UNKNOWN_ERROR_KEY);
	}
	const key = `error.${error.error.code}`;
	const message = t(key, interpolatableParams(error.error.params));
	return message === key ? t(UNKNOWN_ERROR_KEY) : message;
}
