import { upload } from '#lib/stores/upload.svelte.js';

function opensElsewhere(event: MouseEvent): boolean {
	return event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey;
}

/** Closes the finished upload once the router has taken the click on a link to its pattern. */
export function dismissAfterFollowing(event: MouseEvent): void {
	if (opensElsewhere(event)) return;
	setTimeout(() => upload.dismiss());
}
