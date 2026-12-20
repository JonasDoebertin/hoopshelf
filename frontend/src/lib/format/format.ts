import { intlLocale } from '#lib/i18n/index.svelte.js';

const BYTE_UNITS = ['B', 'KB', 'MB', 'GB', 'TB'];

export function formatNumber(value: number, fractionDigits?: number): string {
	return new Intl.NumberFormat(intlLocale(), {
		minimumFractionDigits: fractionDigits,
		maximumFractionDigits: fractionDigits ?? 1
	}).format(value);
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
	return new Intl.DateTimeFormat(intlLocale(), {
		day: 'numeric',
		month: 'short',
		year: 'numeric'
	}).format(new Date(iso));
}
