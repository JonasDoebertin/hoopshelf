import { goto } from '$app/navigation';
import { upload } from '#lib/stores/upload.svelte.js';

function opensElsewhere(event: MouseEvent): boolean {
	return event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey;
}

/** Closes the finished upload and follows a link to one of its patterns. */
export function leaveUploadFor(path: string, event?: MouseEvent): void {
	if (event && opensElsewhere(event)) return;
	event?.preventDefault();
	upload.dismiss();
	// eslint-disable-next-line svelte/no-navigation-without-resolve -- the pattern routes do not exist yet, so resolve() cannot type them
	void goto(path);
}
