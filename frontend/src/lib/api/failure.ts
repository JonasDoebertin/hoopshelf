import type { components } from './schema.js';

type ErrorOut = components['schemas']['ErrorOut'];

/** A request the server answered with an error, or that never reached it. */
export class ApiFailure extends Error {
	constructor(
		readonly body: ErrorOut | undefined,
		readonly status: number | null
	) {
		super(body?.error.code ?? `status ${status ?? 'unknown'}`);
		this.name = 'ApiFailure';
	}
}

type Answer<T> = { data?: T; error?: unknown; response: Response };

async function answerOrFailure<T>(request: Promise<Answer<T>>): Promise<Answer<T>> {
	try {
		return await request;
	} catch {
		throw new ApiFailure(undefined, null);
	}
}

function failureOf(answer: Answer<unknown>): ApiFailure {
	return new ApiFailure(answer.error as ErrorOut | undefined, answer.response.status);
}

export async function dataOrFailure<T>(request: Promise<Answer<T>>): Promise<T> {
	const answer = await answerOrFailure(request);
	if (answer.data !== undefined) return answer.data;
	throw failureOf(answer);
}

/** For requests the server answers without content, such as a delete. */
export async function noContentOrFailure(request: Promise<Answer<unknown>>): Promise<void> {
	const answer = await answerOrFailure(request);
	if (!answer.response.ok) throw failureOf(answer);
}
