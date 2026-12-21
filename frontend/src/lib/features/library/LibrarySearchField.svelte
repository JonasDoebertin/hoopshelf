<script lang="ts">
	import { page } from '$app/state';
	import { SEARCH_TEXT_MAX_LENGTH } from '#lib/api/patterns.js';
	import Field from '#lib/components/Field.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { librarySearch } from './search.svelte.js';

	type Props = {
		placeholder: string;
		/** Takes the focus when the phone header asks for the search. */
		takesFocusRequests?: boolean;
	};

	let { placeholder, takesFocusRequests = false }: Props = $props();

	let input = $state<HTMLInputElement>();

	$effect(() => {
		librarySearch.follow(page.url);
	});

	$effect(() => {
		if (takesFocusRequests && librarySearch.focusRequested && input) {
			librarySearch.focusRequested = false;
			input.focus();
		}
	});
</script>

<Field
	kind="search"
	label={t('search.label')}
	{placeholder}
	maxlength={SEARCH_TEXT_MAX_LENGTH}
	value={librarySearch.text}
	bind:element={input}
	oninput={(event: Event & { currentTarget: HTMLInputElement }) =>
		librarySearch.input(event.currentTarget.value)}
	onclear={() => librarySearch.clear()}
/>
