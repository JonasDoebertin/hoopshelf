import { getUpdateStatus, type UpdateStatus } from '#lib/api/about.js';

const UNREACHABLE: UpdateStatus = {
	state: 'failed',
	latest_version: null,
	latest_release_notes_url: null,
	checked_at: null
};

/** The newest answer about updates; unset while a check is running or has not started. */
export class UpdateCheck {
	status = $state<UpdateStatus>();
	#latestRequest = 0;

	async run(options: { refresh?: boolean } = {}): Promise<void> {
		const request = ++this.#latestRequest;
		this.status = undefined;
		let answer: UpdateStatus;
		try {
			answer = await getUpdateStatus(options);
		} catch {
			answer = UNREACHABLE;
		}
		if (request === this.#latestRequest) this.status = answer;
	}

	/** Forgets what is running and what was answered. */
	reset(): void {
		this.#latestRequest += 1;
		this.status = undefined;
	}
}
