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

function byteUnitOf(bytes: number): { size: number; name: string } {
	let size = 1;
	let index = 0;
	while (bytes / size >= 1024 && index < BYTE_UNITS.length - 1) {
		size *= 1024;
		index += 1;
	}
	return { size, name: BYTE_UNITS[index] };
}

export function formatBytes(bytes: number): string {
	const unit = byteUnitOf(bytes);
	return `${formatNumber(bytes / unit.size)} ${unit.name}`;
}

/** A part of a size as a plain number in the unit `formatBytes` gives the whole: “3.1”. */
export function formatBytesWithin(part: number, whole: number): string {
	return formatNumber(part / byteUnitOf(whole).size);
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

const RELATIVE_UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
	['day', 86_400],
	['hour', 3_600],
	['minute', 60]
];

/** How long before `now` the moment was, in the largest whole unit: “2 hours ago”, “now”. */
export function formatTimeAgo(iso: string, now: number = Date.now()): string {
	const seconds = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
	const formatRelative = formatter(
		'relative time',
		(locale) => new Intl.RelativeTimeFormat(locale, { numeric: 'auto' })
	);
	const [unit, size] = RELATIVE_UNITS.find(([, size]) => seconds >= size) ?? ['second', 1];
	return formatRelative.format(unit === 'second' ? 0 : -Math.floor(seconds / size), unit);
}
