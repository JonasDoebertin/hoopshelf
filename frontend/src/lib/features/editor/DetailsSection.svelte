<script lang="ts">
	import { onDestroy, tick, untrack } from 'svelte';
	import { MediaQuery, SvelteSet } from 'svelte/reactivity';
	import Plus from '@lucide/svelte/icons/plus';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import { suggestTags, TAG_QUERY_MAX_LENGTH, type CategoryRef } from '#lib/api/editing.js';
	import Button from '#lib/components/Button.svelte';
	import Combobox from '#lib/components/Combobox.svelte';
	import Field from '#lib/components/Field.svelte';
	import SuggestionField from '#lib/components/SuggestionField.svelte';
	import TagInput from '#lib/components/TagInput.svelte';
	import Textarea from '#lib/components/Textarea.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import AiSuggestions from './AiSuggestions.svelte';
	import EditorSection from './EditorSection.svelte';

	type Props = {
		editor: Editor;
		categories: CategoryRef[];
		/** Under the title, where the suggested title came from: it matters only in review. */
		showTitleOrigin?: boolean;
		/** An AI service is set up, so she can ask it again. */
		aiEnabled?: boolean;
	};

	let { editor, categories, showTitleOrigin = true, aiEnabled = false }: Props = $props();

	const TAG_QUERY_PAUSE_MS = 200;
	const MAX_TAG_SUGGESTIONS = 5;

	let createdCategories = $state<CategoryRef[]>([]);
	let tagSuggestions = $state<string[]>([]);
	let tagQueryTimer: ReturnType<typeof setTimeout> | undefined;
	let tagQuery = 0;

	/** An accepted suggestion can bring a category the list was loaded without. */
	const categoryOptions = $derived(
		[...categories, ...createdCategories, ...(editor.category ? [editor.category] : [])]
			.filter((option, index, all) => all.findIndex(({ id }) => id === option.id) === index)
			.sort((a, b) => a.name.localeCompare(b.name))
	);

	const ai = $derived(editor.pattern.ai?.status === 'ready' ? editor.pattern.ai : null);
	const titleSuggestion = $derived(shownSuggestion('title', ai?.title));
	const categorySuggestion = $derived(shownSuggestion('category', ai?.category));
	const suggestedTags = $derived(
		ai?.tags.filter((tag) => tag.state === 'pending').map((tag) => tag.value) ?? []
	);

	/** The suggestions she is changing right now, so none of them can be clicked twice. */
	const changing = new SvelteSet<string>();

	let titleInput = $state<HTMLInputElement>();
	let titleBox = $state<HTMLElement>();
	let titleAction = $state<HTMLElement>();
	let categoryInput = $state<HTMLInputElement>();
	let categoryBox = $state<HTMLElement>();
	let categoryAction = $state<HTMLElement>();
	let tagInput = $state<HTMLInputElement>();
	let suggestedTagsGroup = $state<HTMLElement>();
	let dismissAllButton = $state<HTMLElement>();

	type Suggestion = { value: string; state: 'pending' | 'accepted' | 'dismissed' };

	/** An accepted suggestion stays in view only to be taken back in the editor that took it. */
	function shownSuggestion(field: 'title' | 'category', suggestion: Suggestion | null | undefined) {
		if (!suggestion || suggestion.state === 'dismissed') return null;
		if (suggestion.state === 'accepted' && !editor.acceptedHere(field)) return null;
		return { value: suggestion.value, state: suggestion.state };
	}

	/**
	 * Focus follows the suggestion she acted on, unless she went on elsewhere while the answer
	 * was on its way.
	 */
	async function change(
		what: string,
		action: () => Promise<boolean>,
		focusNext: () => void,
		suggestionBox: HTMLElement | undefined
	) {
		if (changing.has(what)) return;
		changing.add(what);
		try {
			await action();
		} finally {
			changing.delete(what);
		}
		await tick();
		const focused = document.activeElement;
		if (!focused || focused === document.body || suggestionBox?.contains(focused)) focusNext();
	}

	function focusTitle() {
		if (titleSuggestion) titleAction?.focus();
		else titleInput?.focus();
	}

	function focusCategory() {
		if (categorySuggestion) categoryAction?.focus();
		else categoryInput?.focus();
	}

	/** Focus moves on to the suggested tag that took the place of the one she handled. */
	function focusSuggestedTag(index: number) {
		const chips = suggestedTagsGroup?.querySelectorAll<HTMLElement>('.suggested-tag') ?? [];
		const next = chips[Math.min(index, chips.length - 1)];
		if (next) next.focus();
		else tagInput?.focus();
	}

	function focusDismissAll() {
		if (dismissAllButton?.isConnected) dismissAllButton.focus();
		else tagInput?.focus();
	}

	const phone = new MediaQuery('max-width: 639px');
	const tagsId = $props.id();
	const suggestion = $derived(editor.pattern.title_suggestion);
	/** A split by ZIP brings back a title someone gave, which no name in the ZIP explains. */
	const isSuggestedTitle = untrack(() => editor.pattern.title === suggestion.value);
	const titleHint = $derived.by(() => {
		const { source, detail } = suggestion;
		if (source === 'pdf_heading') {
			return phone.current
				? t('editor.details.fromHeadingShort')
				: t('editor.details.suggestedFromHeading', { heading: detail });
		}
		if (source === 'design_name') return t('editor.details.fromDesignName');
		if (source === 'folder_name') {
			return phone.current
				? t('editor.details.cleanedFromFolderShort')
				: t('editor.details.cleanedFromFolder', { folder: detail });
		}
		return phone.current
			? t('editor.details.cleanedFromZipShort')
			: t('editor.details.cleanedFromZip', { zip: detail });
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

{#snippet askAgain()}
	<Button
		type="secondary"
		size="sm"
		icon={Sparkles}
		loading={editor.suggestionsComing}
		onclick={() => void editor.askAgain()}
	>
		{t('editor.ai.askAgain')}
	</Button>
{/snippet}

<EditorSection
	title={t('editor.details.title')}
	phoneHeading={false}
	actions={aiEnabled ? askAgain : undefined}
>
	<AiSuggestions {editor} showFailure={aiEnabled || showTitleOrigin} />
	<div class="row">
		<div class="title-field">
			<Field
				bind:element={titleInput}
				label={t('editor.details.titleLabel')}
				value={editor.title}
				hint={showTitleOrigin && isSuggestedTitle ? titleHint : undefined}
				maxlength={200}
				oninput={typeTitle}
				onfocus={() => editor.focusField('title')}
				onblur={() => void editor.blurField('title')}
			/>
			{#if titleSuggestion}
				<div class="suggestion" bind:this={titleBox}>
					<SuggestionField
						bind:action={titleAction}
						{...titleSuggestion}
						busy={changing.has('title')}
						onaccept={() => void change('title', () => editor.acceptTitle(), focusTitle, titleBox)}
						ondismiss={() =>
							void change('title', () => editor.dismissTitle(), focusTitle, titleBox)}
						onundo={() => void change('title', () => editor.undoTitle(), focusTitle, titleBox)}
					/>
				</div>
			{/if}
		</div>
		<div class="category-field">
			<Combobox
				bind:element={categoryInput}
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
			{#if categorySuggestion}
				<div class="suggestion" bind:this={categoryBox}>
					<SuggestionField
						bind:action={categoryAction}
						{...categorySuggestion}
						busy={changing.has('category')}
						onaccept={() =>
							void change('category', () => editor.acceptCategory(), focusCategory, categoryBox)}
						ondismiss={() =>
							void change('category', () => editor.dismissCategory(), focusCategory, categoryBox)}
						onundo={() =>
							void change('category', () => editor.undoCategory(), focusCategory, categoryBox)}
					/>
				</div>
			{/if}
		</div>
	</div>
	<div class="tags-field">
		<TagInput
			bind:element={tagInput}
			label={t('editor.details.tags')}
			tags={editor.tags}
			suggestions={tagSuggestions}
			placeholder={t('editor.details.tagPlaceholder')}
			maxlength={TAG_QUERY_MAX_LENGTH}
			onchange={setTags}
			onquery={queryTags}
		/>
		{#if suggestedTags.length > 0}
			<div
				bind:this={suggestedTagsGroup}
				class="suggested-tags"
				role="group"
				aria-labelledby="{tagsId}-suggested"
			>
				<span class="suggested-label" id="{tagsId}-suggested">{t('editor.ai.suggestedTags')}</span>
				{#each suggestedTags as tag, index (tag)}
					<button
						type="button"
						class="suggested-tag touch-target"
						disabled={changing.has(`tag:${tag}`) || changing.has('tags')}
						aria-label={t('editor.ai.acceptTag', { tag })}
						onclick={() =>
							void change(
								`tag:${tag}`,
								() => editor.acceptTag(tag),
								() => focusSuggestedTag(index),
								suggestedTagsGroup
							)}
					>
						{tag}
						<span class="accept-mark" aria-hidden="true"><Plus size={14} /></span>
					</button>
				{/each}
				<Button
					type="ghost"
					size="sm"
					bind:element={dismissAllButton}
					disabled={changing.has('tags')}
					onclick={() =>
						void change('tags', () => editor.dismissAllTags(), focusDismissAll, suggestedTagsGroup)}
				>
					{t('editor.ai.dismissAll')}
				</Button>
			</div>
		{/if}
	</div>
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
	.suggestion {
		display: contents;
	}

	.row {
		display: grid;
		gap: 20px;
	}

	.title-field,
	.category-field,
	.tags-field {
		display: flex;
		flex-direction: column;
		gap: 8px;
		min-width: 0;
	}

	.suggested-tags {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px;
		padding: 8px 8px 8px 12px;
		border-radius: 10px;
		background: var(--info-soft);
	}

	.suggested-label {
		color: var(--info);
		font: 600 13px/1.3 var(--font-body);
	}

	.suggested-tag {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		height: 36px;
		padding: 0 6px 0 12px;
		border: 1px solid color-mix(in srgb, var(--info) 25%, transparent);
		border-radius: var(--radius-pill);
		background: var(--surface);
		color: var(--text);
		font: 400 14px/1.3 var(--font-body);
		cursor: pointer;
	}

	.suggested-tag:hover:not(:disabled) {
		border-color: var(--info);
	}

	.accept-mark {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 26px;
		height: 26px;
		border-radius: 50%;
		background: var(--accent);
		color: var(--text-inverse);
	}

	.suggested-tag:disabled {
		cursor: default;
		opacity: 0.6;
	}

	.suggested-tag:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	/* Dismiss all, the last of the group, sits at its end. */
	.suggested-tags > :global(:last-child) {
		margin-left: auto;
	}

	@media (min-width: 1200px) {
		.row {
			grid-template-columns: minmax(0, 504fr) minmax(0, 320fr);
		}
	}
</style>
