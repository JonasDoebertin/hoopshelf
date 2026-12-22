import { intlLocale } from '#lib/i18n/index.svelte.js';

const BYTE_UNITS = ['B', 'KB', 'MB', 'GB', 'TB'];

const formatters = new Map<string, unknown>();

/** Building a formatter costs far more than using it, so each locale and kind is built once. */
function formatter<T>(kind: string, create: (locale: string) => T): T {
	const locale = intlLocale();
	const key = `${locale} ${kind}`;
	if (!formatters.has(key)) formatters.set(key, create(locale));
	return formatters.get(key) as T;
}

export function formatNumber(value: number, fractionDigits?: number): string {
	return formatter(
		`number ${fractionDigits}`,
		(locale) =>
			new Intl.NumberFormat(locale, {
				minimumFractionDigits: fractionDigits,
				maximumFractionDigits: fractionDigits ?? 1
			})
	).format(value);
}

export function formatBytes(bytes: number): string {
	let value = bytes;
	let unit = 0;
	while (value >= 1024 && unit < BYTE_UNITS.length - 1) {
		value /= 1024;
		unit += 1;
	}
	return `${formatNumber(value)} ${BYTE_UNITS[unit]}`;
}

export function formatDimensions(widthMm: number, heightMm: number): string {
	return `${formatNumber(widthMm / 10, 1)} x ${formatNumber(heightMm / 10, 1)} cm`;
}

export function formatDate(iso: string): string {
	return formatter(
		'date',
		(locale) => new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short', year: 'numeric' })
	).format(new Date(iso));
}

export function formatList(items: string[]): string {
	return formatter('list', (locale) => new Intl.ListFormat(locale, { type: 'conjunction' })).format(
		items
	);
}
