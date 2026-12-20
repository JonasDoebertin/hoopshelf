type PluralEntry = Partial<Record<Intl.LDMLPluralRule, string>>;
type Entry = string | PluralEntry;
type Catalog = Record<string, Entry>;
type Params = Record<string, string | number>;

const FALLBACK_LOCALE = 'en';

const files = import.meta.glob<Record<string, Entry>>('./*.json', {
	eager: true,
	import: 'default'
});

const catalogs: Record<string, Catalog> = {};
const names: Record<string, string> = {};
const intlLocales: Record<string, string> = {};
const testOnlyEntries: Catalog = {};

for (const [path, content] of Object.entries(files)) {
	const code = path.replace('./', '').replace('.json', '');
	const { ['$name']: name, ['$intl']: intl, ...entries } = content;
	catalogs[code] = entries;
	names[code] = name as string;
	intlLocales[code] = intl as string;
}

export const locales: { code: string; name: string }[] = Object.keys(catalogs)
	.sort()
	.map((code) => ({ code, name: names[code] }));

let locale = $state(FALLBACK_LOCALE);

export function setLocale(code: string): void {
	if (code in catalogs) {
		locale = code;
	}
}

export function currentLocale(): string {
	return locale;
}

export function intlLocale(): string {
	return intlLocales[locale];
}

export function t(key: string, params: Params = {}): string {
	const entry = catalogs[locale][key] ?? catalogs[FALLBACK_LOCALE][key] ?? testOnlyEntries[key];
	if (entry === undefined) {
		return key;
	}
	const template = typeof entry === 'string' ? entry : pluralForm(entry, params.count);
	return fill(template, params);
}

function pluralForm(entry: PluralEntry, count: string | number | undefined): string {
	const category = new Intl.PluralRules(intlLocales[locale]).select(Number(count));
	return entry[category] ?? entry.other ?? '';
}

function fill(template: string, params: Params): string {
	return template.replace(/\{(\w+)\}/g, (placeholder: string, name: string) =>
		name in params ? String(params[name]) : placeholder
	);
}

export function extendCatalogForTest(entries: Catalog): void {
	Object.assign(testOnlyEntries, entries);
}

function placeholdersOf(entry: Entry): Set<string> {
	const texts = typeof entry === 'string' ? [entry] : Object.values(entry);
	return new Set(
		texts.flatMap((text) => [...text.matchAll(/\{(\w+)\}/g)].map((match) => match[1]))
	);
}

function sameMembers(a: Set<string>, b: Set<string>): boolean {
	return a.size === b.size && [...a].every((member) => b.has(member));
}

export function catalogProblems(): string[] {
	const reference = catalogs[FALLBACK_LOCALE];
	const problems: string[] = [];
	for (const [code, catalog] of Object.entries(catalogs)) {
		if (code === FALLBACK_LOCALE) continue;
		const requiredForms = new Intl.PluralRules(intlLocales[code]).resolvedOptions()
			.pluralCategories;
		for (const [key, referenceEntry] of Object.entries(reference)) {
			const entry = catalog[key];
			if (entry === undefined) {
				problems.push(`${code}: missing key ${key}`);
				continue;
			}
			if (typeof referenceEntry !== 'string') {
				if (typeof entry === 'string') {
					problems.push(`${code}: ${key} must be a plural entry`);
					continue;
				}
				for (const form of requiredForms) {
					if (!(form in entry)) problems.push(`${code}: ${key} is missing plural form ${form}`);
				}
			}
			if (!sameMembers(placeholdersOf(referenceEntry), placeholdersOf(entry))) {
				problems.push(`${code}: ${key} has different placeholders than ${FALLBACK_LOCALE}`);
			}
		}
		for (const key of Object.keys(catalog)) {
			if (!(key in reference)) problems.push(`${code}: extra key ${key}`);
		}
	}
	return problems;
}
