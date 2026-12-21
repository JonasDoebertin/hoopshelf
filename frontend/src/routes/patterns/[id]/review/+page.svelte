<script lang="ts">
	import { afterNavigate, beforeNavigate, goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import PatternEditor from '#lib/features/editor/PatternEditor.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { createEditor } from '#lib/stores/editor.svelte.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const editor = $derived(createEditor(data.pattern));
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
		void flushed.then(() => {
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
	subtitle={t('editor.phoneSubtitle', { zip: data.pattern.zip_name })}
	backHref={resolve('/')}
/>

<PatternEditor {editor} categories={data.categories} />
