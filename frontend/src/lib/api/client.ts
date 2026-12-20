import createClient, { type Middleware } from 'openapi-fetch';
import type { paths } from './schema';

const lateBoundFetch: typeof fetch = (input, init) => globalThis.fetch(input, init);

const SIGN_IN_PATH = '/sign-in';

const hoopshelfMiddleware: Middleware = {
	onRequest({ request }) {
		request.headers.set('X-Hoopshelf-Request', '1');
		return request;
	},
	onResponse({ response }) {
		if (response.status === 401 && globalThis.location?.pathname !== SIGN_IN_PATH) {
			globalThis.location.assign(SIGN_IN_PATH);
		}
		return response;
	}
};

export const api = createClient<paths>({
	baseUrl: '',
	fetch: lateBoundFetch
});

api.use(hoopshelfMiddleware);
