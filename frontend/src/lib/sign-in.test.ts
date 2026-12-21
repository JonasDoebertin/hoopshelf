import { describe, expect, it } from 'vitest';
import { destinationAfterSignIn, isSignInPath, signInPath } from './sign-in';

describe('signInPath', () => {
	it('keeps the page she was on, with its query', () => {
		expect(signInPath('/patterns/1/review')).toBe('/sign-in?next=/patterns/1/review');
		expect(signInPath('/?category=Seasons&sort=title')).toBe(
			'/sign-in?next=/%3Fcategory%3DSeasons%26sort%3Dtitle'
		);
	});

	it('keeps the library as its path', () => {
		expect(signInPath('/')).toBe('/sign-in?next=/');
	});
});

describe('destinationAfterSignIn', () => {
	it.each(['/', '/patterns/1/review', '/?category=Seasons', '/settings/password#top'])(
		'goes to %s',
		(next) => {
			expect(destinationAfterSignIn(next)).toBe(next);
		}
	);

	it.each([
		null,
		'',
		'patterns/1',
		'//evil.example',
		'/\\evil.example',
		'/\t/evil.example',
		'https://evil.example/',
		'javascript:alert(1)',
		'/sign-in',
		'/sign-in?next=/'
	])('goes to the library instead of %s', (next) => {
		expect(destinationAfterSignIn(next)).toBe('/');
	});
});

describe('isSignInPath', () => {
	it.each([
		['/sign-in', true],
		['/sign-in/', true],
		['/', false],
		['/sign-in-help', false]
	])('%s is the sign-in page: %s', (path, expected) => {
		expect(isSignInPath(path)).toBe(expected);
	});
});
