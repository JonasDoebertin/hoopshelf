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

/** How long the server asks her to wait, in the words the message puts in place of {wait}. */
function waitParam(params: ErrorOut['error']['params']): { wait?: string } {
	const seconds = params.retry_after_seconds;
	if (typeof seconds !== 'number') return {};
	return {
		wait:
			seconds < 60
				? t('wait.seconds', { count: seconds })
				: t('wait.minutes', { count: Math.ceil(seconds / 60) })
	};
}

export function errorMessage(error: ErrorOut | undefined): string {
	if (!error) {
		return t(UNKNOWN_ERROR_KEY);
	}
	const key = `error.${error.error.code}`;
	const { params } = error.error;
	const message = t(key, { ...interpolatableParams(params), ...waitParam(params) });
	return message === key ? t(UNKNOWN_ERROR_KEY) : message;
}
