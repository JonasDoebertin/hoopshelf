<script lang="ts">
	import { onMount, untrack } from 'svelte';
	import { afterNavigate, beforeNavigate, goto } from '$app/navigation';
	import type { CategoryRef } from '#lib/api/editing.js';
	import type { PatternDetail } from '#lib/api/patterns.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { isSignInPath } from '#lib/sign-in.js';
	import { createEditor } from '#lib/stores/editor.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import type { EditorMode } from './editor-mode.js';
	import PatternEditor from './PatternEditor.svelte';

	type Props = {
		pattern: PatternDetail;
		categories: CategoryRef[];
		mode?: EditorMode;
		aiEnabled?: boolean;
	};

	let { pattern, categories, mode = 'review', aiEnabled = false }: Props = $props();

	// The editor owns the pattern from here on: later load data for the same pattern is older
	// than what she has edited, so it must never replace the editor.
	const editor = createEditor(untrack(() => pattern));
	let resuming = false;

	onMount(() => editor.watchSuggestions(aiEnabled));

	beforeNavigate((navigation) => {
		if (resuming || !editor.hasUnsavedChanges) return;
		if (navigation.to && isSignInPath(navigation.to.url.pathname)) {
			// Her session ended, so nothing can be stored; the sign-in page leads back here.
			editor.handOverUnsavedChanges();
			return;
		}
		const flushed = editor.flush();
		if (navigation.willUnload) {
			if (navigation.type === 'leave') navigation.cancel();
			return;
		}
		const target = navigation.to?.url;
		if (!target) return;
		navigation.cancel();
		if (editor.additions.running) toasts.show(t('fileUpload.uploading'));
		const delta = navigation.type === 'popstate' ? navigation.delta : null;
		void flushed.then((stored) => {
			if (!stored) return;
			resuming = true;
			if (delta !== null) history.go(delta);
			// eslint-disable-next-line svelte/no-navigation-without-resolve -- resumes a navigation SvelteKit already resolved
			else void goto(target);
		});
	});

	afterNavigate(() => {
		resuming = false;
	});

	/** A phone may put the page away or close it without any other warning. */
	function storeBeforeHidden() {
		if (document.visibilityState === 'hidden' && editor.hasUnsavedChanges) void editor.flush();
	}
</script>

<svelte:document onvisibilitychange={storeBeforeHidden} />

<PatternEditor {editor} {categories} {mode} {aiEnabled} />
