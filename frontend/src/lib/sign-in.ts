export const SIGN_IN_PATH = '/sign-in';

const LIBRARY_PATH = '/';
/** Only resolves `next`; `//host` and `/\host` resolve to another origin and are refused. */
const PLACEHOLDER_ORIGIN = 'http://hoopshelf.invalid';

export function isSignInPath(pathname: string): boolean {
	return pathname === SIGN_IN_PATH || pathname === `${SIGN_IN_PATH}/`;
}

/** The sign-in page, remembering the page to open afterwards. Slashes stay readable. */
export function signInPath(next: string): string {
	return `${SIGN_IN_PATH}?next=${encodeURIComponent(next).replaceAll('%2F', '/')}`;
}

/** Where signing in leads: the page she asked for when it belongs to this app, else the library. */
export function destinationAfterSignIn(next: string | null): string {
	if (!next?.startsWith('/')) return LIBRARY_PATH;
	const destination = new URL(next, PLACEHOLDER_ORIGIN);
	if (destination.origin !== PLACEHOLDER_ORIGIN || isSignInPath(destination.pathname)) {
		return LIBRARY_PATH;
	}
	return `${destination.pathname}${destination.search}${destination.hash}`;
}
