import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import type { Plugin } from 'vite';

interface PackageLicense {
	name: string;
	version: string;
	license: string;
	text: string;
}

interface PackageManifest {
	name?: string;
	version?: string;
	license?: string | { type?: string };
	licenses?: { type?: string }[];
}

const LICENSE_FILE = /^(license|licence|copying)/i;
const SCRIPT_FILE = /\.(c|m)?(j|t)s$/i;

function packageRootOf(moduleId: string): string | null {
	const path = moduleId.split('?')[0].replaceAll('\\', '/');
	const marker = '/node_modules/';
	const start = path.lastIndexOf(marker);
	if (start === -1) return null;

	const segments = path.slice(start + marker.length).split('/');
	const nameLength = segments[0].startsWith('@') ? 2 : 1;
	if (segments.length <= nameLength) return null;
	return path.slice(0, start + marker.length) + segments.slice(0, nameLength).join('/');
}

function licenseNameOf(manifest: PackageManifest): string | undefined {
	if (typeof manifest.license === 'string') return manifest.license;
	return manifest.license?.type ?? manifest.licenses?.map((entry) => entry.type).join(' OR ');
}

function licenseTextOf(root: string): string | undefined {
	const files = readdirSync(root)
		.filter((name) => LICENSE_FILE.test(name) && !SCRIPT_FILE.test(name))
		.sort();
	if (files.length === 0) return undefined;
	return files.map((name) => readFileSync(join(root, name), 'utf-8').trim()).join('\n\n');
}

function readPackageLicense(root: string): PackageLicense {
	const manifest = JSON.parse(readFileSync(join(root, 'package.json'), 'utf-8')) as PackageManifest;
	const name = manifest.name ?? root;
	const license = licenseNameOf(manifest);
	const text = licenseTextOf(root);
	if (!license && !text) {
		throw new Error(`The package ${name} declares no license and ships no license file.`);
	}
	return {
		name,
		version: manifest.version ?? '',
		license: license || 'See license text',
		text: text ?? `${license} license; no license file was shipped with this package.`
	};
}

export function licenses(): Plugin {
	return {
		name: 'hoopshelf:licenses',
		apply: 'build',
		generateBundle(_, bundle) {
			if (this.environment.name !== 'client') return;

			const roots = new Set<string>();
			const root = this.environment.config.root;
			const sources = [...this.getModuleIds()];
			for (const output of Object.values(bundle)) {
				if (output.type === 'asset') {
					sources.push(...output.originalFileNames.map((name) => resolve(root, name)));
				}
			}
			for (const source of sources) {
				const packageRoot = packageRootOf(source);
				if (packageRoot && existsSync(join(packageRoot, 'package.json'))) roots.add(packageRoot);
			}

			const packages = new Map<string, PackageLicense>();
			try {
				for (const root of roots) {
					const entry = readPackageLicense(root);
					packages.set(`${entry.name}@${entry.version}`, entry);
				}
			} catch (error) {
				this.error(error instanceof Error ? error.message : String(error));
			}

			this.emitFile({
				type: 'asset',
				fileName: 'licenses.json',
				source: JSON.stringify(
					[...packages.values()].sort((a, b) => a.name.localeCompare(b.name, 'en'))
				)
			});
		}
	};
}
