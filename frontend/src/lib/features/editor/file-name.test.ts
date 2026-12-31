import { describe, expect, it } from 'vitest';
import { splitFileName } from './file-name.js';

describe('splitFileName', () => {
	it.each([
		['Garnliste.xlsx', 'Garnliste', '.xlsx'],
		['Leaves v1.2.pdf', 'Leaves v1.2', '.pdf'],
		['README', 'README', ''],
		['.htaccess', '.htaccess', '']
	])('splits %s', (name, stem, extension) => {
		expect(splitFileName(name)).toEqual({ stem, extension });
	});
});
