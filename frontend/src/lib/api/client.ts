import createClient from 'openapi-fetch';
import type { paths } from './schema';

const lateBoundFetch: typeof fetch = (input, init) => globalThis.fetch(input, init);

export const api = createClient<paths>({
	baseUrl: '',
	fetch: lateBoundFetch
});
