import type { components } from './schema.js';

type ErrorOut = components['schemas']['ErrorOut'];

export const SIGN_IN_REQUIRED = 'sign_in_required';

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

/** The session ended; the API client already leads her to the sign-in page. */
export function isSignInRequired(error: unknown): boolean {
	return error instanceof ApiFailure && error.body?.error.code === SIGN_IN_REQUIRED;
}

type Answer<T> = { data?: T; error?: unknown; response: Response };

async function answerOrFailure<T>(request: Promise<Answer<T>>): Promise<Answer<T>> {
	try {
		return await request;
	} catch {
		throw new ApiFailure(undefined, null);
	}
}

/** A proxy in front of the server may answer with a page of its own instead of an error body. */
function errorBodyOf(error: unknown): ErrorOut | undefined {
	const code = (error as Partial<ErrorOut> | null | undefined)?.error?.code;
	return typeof code === 'string' ? (error as ErrorOut) : undefined;
}

function failureOf(answer: Answer<unknown>): ApiFailure {
	return new ApiFailure(errorBodyOf(answer.error), answer.response.status);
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
