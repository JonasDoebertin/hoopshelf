import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';

export const SUGGESTED_TITLE = 'Autumn Leaves Set';

const chatCompletion = {
	id: 'chatcmpl-e2e',
	object: 'chat.completion',
	choices: [
		{
			index: 0,
			finish_reason: 'stop',
			message: {
				role: 'assistant',
				content: JSON.stringify({
					title: SUGGESTED_TITLE,
					category: 'Seasons',
					tags: ['leaf', 'autumn']
				})
			}
		}
	]
};

/** An OpenAI-compatible service on this machine that answers every request with the same suggestion. */
export async function startAiService() {
	let held: (() => void)[] | null = null;
	let requestCount = 0;
	const server = createServer((request, response) => {
		request.resume();
		request.on('end', () => {
			requestCount += 1;
			const answer = () => {
				response.writeHead(200, { 'Content-Type': 'application/json' });
				response.end(JSON.stringify(chatCompletion));
			};
			if (held) held.push(answer);
			else answer();
		});
	});
	await new Promise<void>((listening) => server.listen(0, '127.0.0.1', listening));
	const { port } = server.address() as AddressInfo;
	const release = () => {
		const answers = held ?? [];
		held = null;
		for (const answer of answers) answer();
	};
	return {
		url: `http://127.0.0.1:${port}/v1/chat/completions`,
		requestCount: () => requestCount,
		/** Keeps every answer back until `release`. */
		hold: () => {
			held ??= [];
		},
		release,
		stop: () =>
			new Promise<void>((stopped) => {
				release();
				server.closeAllConnections();
				server.close(() => stopped());
			})
	};
}
