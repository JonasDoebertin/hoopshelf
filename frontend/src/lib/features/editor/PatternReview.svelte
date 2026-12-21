<script lang="ts">
	import { untrack } from 'svelte';
	import { afterNavigate, beforeNavigate, goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import type { CategoryRef } from '#lib/api/editing.js';
	import type { PatternDetail } from '#lib/api/patterns.js';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { createEditor } from '#lib/stores/editor.svelte.js';
	import PatternEditor from './PatternEditor.svelte';

	type Props = {
		pattern: PatternDetail;
		categories: CategoryRef[];
	};

	let { pattern, categories }: Props = $props();

	// The editor owns the pattern from here on: later load data for the same pattern is older
	// than what she has edited, so it must never replace the editor.
	const editor = createEditor(untrack(() => pattern));
	let resuming = false;

	beforeNavigate((navigation) => {
		if (resuming || !editor.hasUnsavedChanges) return;
		const flushed = editor.flush();
		if (navigation.willUnload) {
			if (navigation.type === 'leave') navigation.cancel();
			return;
		}
		const target = navigation.to?.url;
		if (!target) return;
		navigation.cancel();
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
</script>

<PhonePageHeader
	title={t('review.title')}
	subtitle={t('editor.phoneSubtitle', { zip: editor.pattern.zip_name })}
	backHref={resolve('/')}
/>

<PatternEditor {editor} {categories} />
