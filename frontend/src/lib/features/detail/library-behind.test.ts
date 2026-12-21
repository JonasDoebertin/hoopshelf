import { describe, expect, it } from 'vitest';
import { libraryIsBehind } from './library-behind.js';

describe('libraryIsBehind', () => {
	it('is true when she came from the library by a link or goto', () => {
		expect(libraryIsBehind({ type: 'link', fromLibrary: true }, undefined)).toBe(true);
		expect(libraryIsBehind({ type: 'goto', fromLibrary: true }, false)).toBe(true);
	});

	it('is false when she came from anywhere else or opened the page directly', () => {
		expect(libraryIsBehind({ type: 'goto', fromLibrary: false }, true)).toBe(false);
		expect(libraryIsBehind({ type: 'enter', fromLibrary: false }, undefined)).toBe(false);
	});

	it('is true when she went forward from the library to this page', () => {
		expect(libraryIsBehind({ type: 'popstate', delta: 1, fromLibrary: true }, false)).toBe(true);
	});

	it('keeps what it knew when she comes back to this page', () => {
		expect(libraryIsBehind({ type: 'popstate', delta: -1, fromLibrary: false }, true)).toBe(true);
		expect(libraryIsBehind({ type: 'popstate', delta: -1, fromLibrary: false }, undefined)).toBe(
			false
		);
	});
});
