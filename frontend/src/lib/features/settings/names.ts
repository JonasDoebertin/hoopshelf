import { intlLocale } from '#lib/i18n/index.svelte.js';

type Named = { name: string };

export function byName(a: Named, b: Named): number {
	return a.name.localeCompare(b.name, intlLocale(), { sensitivity: 'base' });
}

/** Upper case first turns "ß" into "ss", as the server does. */
function withoutCase(text: string): string {
	return text.toUpperCase().toLowerCase();
}

/** Two names with the same key are one tag to the server. */
export function tagKey(name: string): string {
	return withoutCase(name.normalize('NFC').trim().replace(/\s+/g, ' '));
}

/** The form a filter compares: "Ärmel" and "armel" are the same. */
function folded(text: string): string {
	return withoutCase(text.normalize('NFKD').replace(/\p{M}/gu, ''));
}

/** Whether the name holds the filter text, also inside a word. */
export function matchesFilter(name: string, filter: string): boolean {
	return folded(name).includes(folded(filter.trim()));
}
