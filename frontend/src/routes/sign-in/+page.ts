import { redirect } from '@sveltejs/kit';
import { destinationAfterSignIn } from '#lib/sign-in.js';
import { session } from '#lib/stores/session.svelte.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ parent, url }) => {
	await parent();
	const next = destinationAfterSignIn(url.searchParams.get('next'), url.origin);
	if (session.data && !session.data.password_required) redirect(307, '/');
	if (session.data?.signed_in) redirect(307, next);
	return { next, passwordSource: session.data?.password_source ?? null };
};
