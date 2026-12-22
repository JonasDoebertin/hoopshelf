type PluralEntry = Partial<Record<Intl.LDMLPluralRule, string>>;
type Entry = string | PluralEntry;
type Catalog = Record<string, Entry>;
type Params = Record<string, string | number>;

export const FALLBACK_LOCALE = 'en';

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
		if (typeof document !== 'undefined') {
			document.documentElement.lang = code;
		}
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

const pluralRules: Record<string, Intl.PluralRules> = {};

function pluralRulesOf(intl: string): Intl.PluralRules {
	pluralRules[intl] ??= new Intl.PluralRules(intl);
	return pluralRules[intl];
}

function pluralForm(entry: PluralEntry, count: string | number | undefined): string {
	const category = pluralRulesOf(intlLocales[locale]).select(Number(count));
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

type RawCatalog = Record<string, Entry>;

export function catalogProblems(): string[] {
	return findCatalogProblems(rawCatalogs());
}

function rawCatalogs(): Record<string, RawCatalog> {
	return Object.fromEntries(
		Object.entries(files).map(([path, content]) => [
			path.replace('./', '').replace('.json', ''),
			content
		])
	);
}

export function findCatalogProblems(raw: Record<string, RawCatalog>): string[] {
	const problems: string[] = [];
	const reference = withoutMetadata(raw[FALLBACK_LOCALE] ?? {});
	for (const [code, content] of Object.entries(raw)) {
		for (const field of ['$name', '$intl']) {
			if (typeof content[field] !== 'string') problems.push(`${code}: missing ${field}`);
		}
		const catalog = withoutMetadata(content);
		for (const [key, entry] of Object.entries(catalog)) {
			if (typeof entry !== 'string' && typeof entry.other !== 'string') {
				problems.push(`${code}: ${key} is missing plural form other`);
			}
		}
		if (code !== FALLBACK_LOCALE) {
			problems.push(...compareWithReference(code, catalog, reference, content['$intl']));
		}
	}
	return problems;
}

function withoutMetadata(content: RawCatalog): Catalog {
	return Object.fromEntries(Object.entries(content).filter(([key]) => !key.startsWith('$')));
}

function compareWithReference(
	code: string,
	catalog: Catalog,
	reference: Catalog,
	intl: Entry | undefined
): string[] {
	const problems: string[] = [];
	const requiredForms =
		typeof intl === 'string' ? new Intl.PluralRules(intl).resolvedOptions().pluralCategories : [];
	for (const [key, referenceEntry] of Object.entries(reference)) {
		const entry = catalog[key];
		if (entry === undefined) {
			problems.push(`${code}: missing key ${key}`);
			continue;
		}
		if (typeof referenceEntry !== typeof entry) {
			const expected = typeof referenceEntry === 'string' ? 'a plain string' : 'a plural entry';
			problems.push(`${code}: ${key} must be ${expected}`);
			continue;
		}
		if (typeof entry !== 'string') {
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
	return problems;
}
