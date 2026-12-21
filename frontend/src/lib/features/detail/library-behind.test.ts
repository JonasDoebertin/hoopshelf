import { describe, expect, it } from 'vitest';
import { arrivedFromLibrary } from './library-behind.js';

describe('arrivedFromLibrary', () => {
	it('is true when she opened the page from the library by a link or goto', () => {
		expect(arrivedFromLibrary({ type: 'link', shallow: false, fromLibrary: true })).toBe(true);
		expect(arrivedFromLibrary({ type: 'goto', shallow: false, fromLibrary: true })).toBe(true);
	});

	it('is false when she came from anywhere else or opened the page directly', () => {
		expect(arrivedFromLibrary({ type: 'goto', shallow: false, fromLibrary: false })).toBe(false);
		expect(arrivedFromLibrary({ type: 'enter', shallow: false, fromLibrary: false })).toBe(false);
	});

	it('leaves entries reached by back, forward or a state change to what they recorded', () => {
		expect(arrivedFromLibrary({ type: 'popstate', shallow: false, fromLibrary: true })).toBe(false);
		expect(arrivedFromLibrary({ type: 'goto', shallow: true, fromLibrary: true })).toBe(false);
	});
});
