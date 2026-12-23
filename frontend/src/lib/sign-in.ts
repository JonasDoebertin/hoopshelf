export const SIGN_IN_PATH = '/sign-in';

const LIBRARY_PATH = '/';

export function isSignInPath(pathname: string): boolean {
	return pathname === SIGN_IN_PATH || pathname === `${SIGN_IN_PATH}/`;
}

/** The sign-in page, remembering the page to open afterwards. Slashes stay readable. */
export function signInPath(next: string): string {
	return `${SIGN_IN_PATH}?next=${encodeURIComponent(next).replaceAll('%2F', '/')}`;
}

/**
 * Where signing in leads: the page she asked for when it belongs to this app, else the library.
 * `next` is resolved first, so dot segments cannot turn it into `//host` afterwards.
 */
export function destinationAfterSignIn(next: string | null, origin: string): string {
	if (!next?.startsWith('/')) return LIBRARY_PATH;
	const destination = new URL(next, origin);
	const { pathname, search, hash } = destination;
	const leavesTheApp =
		destination.origin !== origin || pathname.startsWith('//') || pathname.startsWith('/\\');
	if (leavesTheApp || isSignInPath(pathname)) return LIBRARY_PATH;
	return `${pathname}${search}${hash}`;
}
