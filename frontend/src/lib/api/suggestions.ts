import { api } from './client.js';
import { dataOrFailure } from './failure.js';
import type { PatternDetail } from './patterns.js';
import type { components } from './schema.js';

export type AiSuggestions = components['schemas']['AiSuggestions'];
export type SuggestionState = components['schemas']['AiSuggestion']['state'];
export type SuggestionField = 'title' | 'category';
export type JobOut = components['schemas']['JobOut'];

export const AI_STEP = 'ai_suggestions';

export function setSuggestionState(
	patternId: number,
	field: SuggestionField,
	state: SuggestionState
): Promise<PatternDetail> {
	const params = { path: { pattern_id: patternId } };
	const body = { state };
	return dataOrFailure(
		field === 'title'
			? api.PUT('/api/patterns/{pattern_id}/suggestions/title', { params, body })
			: api.PUT('/api/patterns/{pattern_id}/suggestions/category', { params, body })
	);
}

/** The tag travels as one path segment: the client encodes it with `encodeURIComponent`. */
export function setTagSuggestionState(
	patternId: number,
	tag: string,
	state: SuggestionState
): Promise<PatternDetail> {
	return dataOrFailure(
		api.PUT('/api/patterns/{pattern_id}/suggestions/tags/{tag}', {
			params: { path: { pattern_id: patternId, tag } },
			body: { state }
		})
	);
}

export function dismissTagSuggestions(patternId: number): Promise<PatternDetail> {
	return dataOrFailure(
		api.PUT('/api/patterns/{pattern_id}/suggestions/tags', {
			params: { path: { pattern_id: patternId } },
			body: { state: 'dismissed' }
		})
	);
}

/** Queues a new request to the AI service, or answers the job that will already ask. */
export function askForSuggestions(patternId: number): Promise<JobOut> {
	return dataOrFailure(
		api.POST('/api/patterns/{pattern_id}/suggestions', {
			params: { path: { pattern_id: patternId } }
		})
	);
}

export function getJob(jobId: string): Promise<JobOut> {
	return dataOrFailure(api.GET('/api/uploads/{job_id}', { params: { path: { job_id: jobId } } }));
}

export async function listActiveJobs(): Promise<JobOut[]> {
	return (await dataOrFailure(api.GET('/api/uploads'))).jobs;
}

/** Whether the job will still ask the AI service, or is asking it right now. */
export function willAskForSuggestions(job: JobOut): boolean {
	return (
		(job.state === 'queued' || job.state === 'running') &&
		job.steps.some(
			(step) => step.key === AI_STEP && (step.state === 'pending' || step.state === 'active')
		)
	);
}

export function hasPendingSuggestion(ai: AiSuggestions | null): boolean {
	if (ai?.status !== 'ready') return false;
	return (
		ai.title?.state === 'pending' ||
		ai.category?.state === 'pending' ||
		ai.tags.some((tag) => tag.state === 'pending')
	);
}
