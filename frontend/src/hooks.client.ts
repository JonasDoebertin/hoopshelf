import type { HandleClientError } from '@sveltejs/kit/hooks';
import { isSignInRequired } from '#lib/api/failure.js';

/** Logs what SvelteKit logs by default, except a page that leads to the sign-in page. */
export const handleError: HandleClientError = ({ kind, error }) => {
	if (kind === 'unknown' && !isSignInRequired(error)) console.error(error);
};
