import { describe, expect, it } from 'vitest';
import { arrivedFrom } from './entry-behind.js';

describe('arrivedFrom', () => {
	it('is true when she opened the page from that page by a link or goto', () => {
		expect(arrivedFrom({ type: 'link', shallow: false, fromThatPage: true })).toBe(true);
		expect(arrivedFrom({ type: 'goto', shallow: false, fromThatPage: true })).toBe(true);
	});

	it('is false when she came from anywhere else or opened the page directly', () => {
		expect(arrivedFrom({ type: 'goto', shallow: false, fromThatPage: false })).toBe(false);
		expect(arrivedFrom({ type: 'enter', shallow: false, fromThatPage: false })).toBe(false);
	});

	it('leaves entries reached by back, forward or a state change to what they recorded', () => {
		expect(arrivedFrom({ type: 'popstate', shallow: false, fromThatPage: true })).toBe(false);
		expect(arrivedFrom({ type: 'goto', shallow: true, fromThatPage: true })).toBe(false);
	});
});
