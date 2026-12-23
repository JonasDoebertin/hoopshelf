import { describe, expect, it } from 'vitest';
import { ApiFailure, dataOrFailure, noContentOrFailure } from './failure.js';

const categoryExists = { error: { code: 'category_exists', params: {} } };

function answer(status: number, fields: { data?: unknown; error?: unknown } = {}) {
	return Promise.resolve({ ...fields, response: new Response(null, { status }) });
}

async function failureOf(request: Promise<unknown>): Promise<ApiFailure> {
	try {
		await request;
	} catch (failure) {
		if (failure instanceof ApiFailure) return failure;
		throw failure;
	}
	throw new Error('The request did not fail');
}

describe('dataOrFailure', () => {
	it('answers the data of a successful request', async () => {
		await expect(dataOrFailure(answer(200, { data: { id: 1 } }))).resolves.toEqual({ id: 1 });
	});

	it('fails with the error the server sent', async () => {
		const failure = await failureOf(dataOrFailure(answer(409, { error: categoryExists })));

		expect(failure.body).toEqual(categoryExists);
		expect(failure.status).toBe(409);
	});

	it('fails without a body when a proxy answers with a page of its own', async () => {
		const failure = await failureOf(dataOrFailure(answer(503, { error: 'Service unavailable' })));

		expect(failure.body).toBeUndefined();
		expect(failure.status).toBe(503);
	});
});

describe('noContentOrFailure', () => {
	it('settles when the server answers without content', async () => {
		await expect(noContentOrFailure(answer(204))).resolves.toBeUndefined();
	});

	it('fails with the error the server sent', async () => {
		const failure = await failureOf(noContentOrFailure(answer(404, { error: categoryExists })));

		expect(failure.body).toEqual(categoryExists);
		expect(failure.status).toBe(404);
	});

	it('fails without a status when the request never reached the server', async () => {
		const failure = await failureOf(noContentOrFailure(Promise.reject(new TypeError('offline'))));

		expect(failure.body).toBeUndefined();
		expect(failure.status).toBeNull();
	});
});
