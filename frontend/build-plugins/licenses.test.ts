import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { licenses } from './licenses.ts';

interface Emitted {
	fileName: string;
	source: string;
}

interface ListedLicense {
	name: string;
	version: string;
	license: string;
	text: string;
}

let project: string;

beforeEach(() => {
	project = mkdtempSync(join(tmpdir(), 'hoopshelf-licenses-'));
});

afterEach(() => {
	rmSync(project, { recursive: true, force: true });
});

function installPackage(
	name: string,
	manifest: Record<string, unknown>,
	files: Record<string, string> = {}
): string {
	const root = join(project, 'node_modules', name);
	mkdirSync(root, { recursive: true });
	writeFileSync(
		join(root, 'package.json'),
		JSON.stringify({ name, version: '1.0.0', ...manifest })
	);
	for (const [file, content] of Object.entries(files)) writeFileSync(join(root, file), content);
	return join(root, 'index.js');
}

function bundle(
	moduleIds: string[],
	environment = 'client',
	assetSources: string[] = []
): Emitted[] {
	const emitted: Emitted[] = [];
	const context = {
		environment: { name: environment, config: { root: project } },
		getModuleIds: () => moduleIds[Symbol.iterator](),
		emitFile: (file: Emitted) => emitted.push(file),
		error: (message: string): never => {
			throw new Error(message);
		}
	};
	const hook = licenses().generateBundle as (
		this: unknown,
		options: object,
		bundle: object
	) => void;
	const assets = Object.fromEntries(
		assetSources.map((source, index) => [
			`asset-${index}`,
			{ type: 'asset', originalFileNames: [source] }
		])
	);
	hook.call(context, {}, assets);
	return emitted;
}

function listed(emitted: Emitted[]): ListedLicense[] {
	expect(emitted).toHaveLength(1);
	expect(emitted[0].fileName).toBe('licenses.json');
	return JSON.parse(emitted[0].source) as ListedLicense[];
}

describe('licenses plugin', () => {
	it('collects the license of every bundled package', () => {
		const plain = installPackage('plain', { license: 'MIT' }, { LICENSE: 'Plain license text\n' });
		const scoped = installPackage(
			'@scope/pkg',
			{ license: 'ISC' },
			{ 'LICENSE.md': 'Scoped license text' }
		);

		const result = listed(bundle([plain, scoped.replace('index.js', 'lib/deep/file.js')]));

		expect(result).toEqual([
			{ name: '@scope/pkg', version: '1.0.0', license: 'ISC', text: 'Scoped license text' },
			{ name: 'plain', version: '1.0.0', license: 'MIT', text: 'Plain license text' }
		]);
	});

	it("ignores the app's own modules", () => {
		const own = join(project, 'src', 'lib', 'app.ts');

		expect(listed(bundle([own, '\0virtual:module']))).toEqual([]);
	});

	it('fails the build for a package without a license', () => {
		const unlicensed = installPackage('unlicensed', {});

		expect(() => bundle([unlicensed])).toThrow(/unlicensed/);
	});

	it('falls back to the license text when the declared license is empty', () => {
		const empty = installPackage('empty', { license: '' }, { LICENSE: 'Empty license text' });

		expect(listed(bundle([empty]))).toEqual([
			{ name: 'empty', version: '1.0.0', license: 'See license text', text: 'Empty license text' }
		]);
	});

	it('lists a package once', () => {
		const first = installPackage('once', { license: 'MIT' }, { LICENSE: 'Once' });
		const second = first.replace('index.js', 'other.js?v=123');

		expect(listed(bundle([first, second]))).toHaveLength(1);
	});

	it('collects packages that only reach the build through assets such as CSS-imported fonts', () => {
		const font = installPackage(
			'@fontsource/some-font',
			{ license: 'OFL-1.1' },
			{ LICENSE: 'Font license' }
		);
		const fontFile = join(font, '..', 'files', 'some-font.woff2');
		const relativeFontFile = fontFile.slice(project.length + 1);

		const result = listed(bundle([], 'client', [relativeFontFile]));

		expect(result.map((entry) => entry.name)).toEqual(['@fontsource/some-font']);
	});

	it('does nothing outside the client build', () => {
		const plain = installPackage('plain', { license: 'MIT' });

		expect(bundle([plain], 'ssr')).toEqual([]);
	});
});
