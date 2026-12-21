<script lang="ts">
	import { onDestroy } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import { suggestTags, TAG_QUERY_MAX_LENGTH, type CategoryRef } from '#lib/api/editing.js';
	import Combobox from '#lib/components/Combobox.svelte';
	import Field from '#lib/components/Field.svelte';
	import TagInput from '#lib/components/TagInput.svelte';
	import Textarea from '#lib/components/Textarea.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import EditorSection from './EditorSection.svelte';

	type Props = {
		editor: Editor;
		categories: CategoryRef[];
		/** Under the title, where the suggested title came from: it matters only in review. */
		showTitleOrigin?: boolean;
	};

	let { editor, categories, showTitleOrigin = true }: Props = $props();

	const TAG_QUERY_PAUSE_MS = 200;
	const MAX_TAG_SUGGESTIONS = 5;

	let createdCategories = $state<CategoryRef[]>([]);
	let tagSuggestions = $state<string[]>([]);
	let tagQueryTimer: ReturnType<typeof setTimeout> | undefined;
	let tagQuery = 0;

	const categoryOptions = $derived(
		[
			...categories,
			...createdCategories.filter((created) => !categories.some(({ id }) => id === created.id))
		].sort((a, b) => a.name.localeCompare(b.name))
	);

	const phone = new MediaQuery('max-width: 639px');
	const suggestion = $derived(editor.pattern.title_suggestion);
	const titleHint = $derived.by(() => {
		const fromHeading = suggestion.source === 'pdf_heading';
		if (phone.current) {
			return fromHeading
				? t('editor.details.fromHeadingShort')
				: t('editor.details.cleanedFromZipShort');
		}
		return fromHeading
			? t('editor.details.suggestedFromHeading', { heading: suggestion.detail })
			: t('editor.details.cleanedFromZip', { zip: suggestion.detail });
	});

	async function createCategory(name: string) {
		const category = await editor.createCategory(name);
		if (category) createdCategories.push({ id: category.id, name: category.name });
	}

	function queryTags(text: string) {
		clearTimeout(tagQueryTimer);
		const query = ++tagQuery;
		const trimmed = text.trim();
		if (!trimmed) {
			tagSuggestions = [];
			return;
		}
		tagQueryTimer = setTimeout(() => {
			void suggestTags(trimmed)
				.catch(() => [])
				.then((names) => {
					if (query === tagQuery) tagSuggestions = names.slice(0, MAX_TAG_SUGGESTIONS);
				});
		}, TAG_QUERY_PAUSE_MS);
	}

	type InputEvent = Event & { currentTarget: HTMLInputElement | HTMLTextAreaElement };

	const typeTitle = (event: InputEvent) => editor.setTitle(event.currentTarget.value);
	const typeNotes = (event: InputEvent) => editor.setNotes(event.currentTarget.value);
	const selectCategory = (option: CategoryRef) =>
		editor.setCategory({ id: option.id, name: option.name });
	const setTags = (tags: string[]) => editor.setTags(tags);

	onDestroy(() => clearTimeout(tagQueryTimer));
</script>

<EditorSection title={t('editor.details.title')} phoneHeading={false}>
	<div class="row">
		<div class="title-field">
			<Field
				label={t('editor.details.titleLabel')}
				value={editor.title}
				hint={showTitleOrigin ? titleHint : undefined}
				maxlength={200}
				oninput={typeTitle}
				onfocus={() => editor.focusField('title')}
				onblur={() => void editor.blurField('title')}
			/>
		</div>
		<div class="category-field">
			<Combobox
				label={t('editor.details.category')}
				value={editor.category}
				options={categoryOptions}
				hint={t('editor.details.categoryHint')}
				createLabel={(name: string) => t('editor.details.createCategory', { name })}
				noneLabel={t('editor.details.noCategory')}
				onselect={selectCategory}
				oncreate={(name: string) => void createCategory(name)}
				onclear={() => editor.setCategory(null)}
			/>
		</div>
	</div>
	<TagInput
		label={t('editor.details.tags')}
		tags={editor.tags}
		suggestions={tagSuggestions}
		placeholder={t('editor.details.tagPlaceholder')}
		maxlength={TAG_QUERY_MAX_LENGTH}
		onchange={setTags}
		onquery={queryTags}
	/>
	<Textarea
		label={t('editor.details.notes')}
		value={editor.notes}
		maxlength={20000}
		rows={4}
		oninput={typeNotes}
		onfocus={() => editor.focusField('notes')}
		onblur={() => void editor.blurField('notes')}
	/>
</EditorSection>

<style>
	.row {
		display: grid;
		gap: 20px;
	}

	.title-field,
	.category-field {
		min-width: 0;
	}

	@media (min-width: 1200px) {
		.row {
			grid-template-columns: minmax(0, 504fr) minmax(0, 320fr);
		}
	}
</style>
