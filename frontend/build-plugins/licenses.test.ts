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

function bundle(moduleIds: string[], environment = 'client'): Emitted[] {
	const emitted: Emitted[] = [];
	const context = {
		environment: { name: environment },
		getModuleIds: () => moduleIds[Symbol.iterator](),
		emitFile: (file: Emitted) => emitted.push(file),
		error: (message: string): never => {
			throw new Error(message);
		}
	};
	const hook = licenses().generateBundle as (this: unknown) => void;
	hook.call(context);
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

	it('lists a package once', () => {
		const first = installPackage('once', { license: 'MIT' }, { LICENSE: 'Once' });
		const second = first.replace('index.js', 'other.js?v=123');

		expect(listed(bundle([first, second]))).toHaveLength(1);
	});

	it('does nothing outside the client build', () => {
		const plain = installPackage('plain', { license: 'MIT' });

		expect(bundle([plain], 'ssr')).toEqual([]);
	});
});
