import type { HandleClientError } from '@sveltejs/kit/hooks';
import { ApiFailure } from '#lib/api/failure.js';

/**
 * Logs what SvelteKit logs by default, except a request the server turned away or that never
 * reached it: the error page already says so, and the sign-in page explains an ended session.
 */
export const handleError: HandleClientError = ({ kind, error }) => {
	if (kind === 'unknown' && !(error instanceof ApiFailure)) console.error(error);
};
