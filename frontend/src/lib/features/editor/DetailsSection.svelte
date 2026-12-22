<script lang="ts">
	import { onDestroy } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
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
	const titleSuggestion = $derived(shownSuggestion(ai?.title));
	const categorySuggestion = $derived(shownSuggestion(ai?.category));
	const suggestedTags = $derived(
		ai?.tags.filter((tag) => tag.state === 'pending').map((tag) => tag.value) ?? []
	);

	/** What she is changing about a suggestion right now, so it cannot be clicked twice. */
	let changing = $state<string | null>(null);

	type Suggestion = { value: string; state: 'pending' | 'accepted' | 'dismissed' };

	function shownSuggestion(suggestion: Suggestion | null | undefined) {
		if (!suggestion || suggestion.state === 'dismissed') return null;
		return { value: suggestion.value, state: suggestion.state };
	}

	async function change(what: string, action: () => Promise<boolean>) {
		changing = what;
		try {
			await action();
		} finally {
			changing = null;
		}
	}

	const phone = new MediaQuery('max-width: 639px');
	const tagsId = $props.id();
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
	<AiSuggestions {editor} />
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
			{#if titleSuggestion}
				<SuggestionField
					{...titleSuggestion}
					busy={changing === 'title'}
					onaccept={() => void change('title', () => editor.acceptTitle())}
					ondismiss={() => void change('title', () => editor.dismissTitle())}
					onundo={() => void change('title', () => editor.undoTitle())}
				/>
			{/if}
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
			{#if categorySuggestion}
				<SuggestionField
					{...categorySuggestion}
					busy={changing === 'category'}
					onaccept={() => void change('category', () => editor.acceptCategory())}
					ondismiss={() => void change('category', () => editor.dismissCategory())}
					onundo={() => void change('category', () => editor.undoCategory())}
				/>
			{/if}
		</div>
	</div>
	<div class="tags-field">
		<TagInput
			label={t('editor.details.tags')}
			tags={editor.tags}
			suggestions={tagSuggestions}
			placeholder={t('editor.details.tagPlaceholder')}
			maxlength={TAG_QUERY_MAX_LENGTH}
			onchange={setTags}
			onquery={queryTags}
		/>
		{#if suggestedTags.length > 0}
			<div class="suggested-tags" role="group" aria-labelledby="{tagsId}-suggested">
				<span class="suggested-label" id="{tagsId}-suggested">{t('editor.ai.suggestedTags')}</span>
				{#each suggestedTags as tag (tag)}
					<button
						type="button"
						class="suggested-tag touch-target"
						disabled={changing === `tag:${tag}` || changing === 'tags'}
						aria-label={t('editor.ai.acceptTag', { tag })}
						onclick={() => void change(`tag:${tag}`, () => editor.acceptTag(tag))}
					>
						<Plus size={14} aria-hidden="true" />
						{tag}
					</button>
				{/each}
				<button
					type="button"
					class="dismiss-all touch-target"
					disabled={changing === 'tags'}
					onclick={() => void change('tags', () => editor.dismissAllTags())}
				>
					{t('editor.ai.dismissAll')}
				</button>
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
		gap: 6px 8px;
	}

	.suggested-label {
		color: var(--accent-ink);
		font: 700 13px/1.3 var(--font-body);
	}

	.suggested-tag {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		padding: 4px 12px 4px 8px;
		border: 1px dashed var(--accent);
		border-radius: var(--radius-pill);
		background: var(--accent-soft);
		color: var(--accent-ink);
		font: 600 14px/1.3 var(--font-body);
		cursor: pointer;
	}

	.suggested-tag:hover:not(:disabled) {
		border-style: solid;
	}

	.dismiss-all {
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--text-muted);
		font: 600 13px/1.3 var(--font-body);
		text-decoration: underline;
		cursor: pointer;
	}

	.dismiss-all:hover:not(:disabled) {
		color: var(--text);
	}

	.suggested-tag:disabled,
	.dismiss-all:disabled {
		cursor: default;
		opacity: 0.6;
	}

	.suggested-tag:focus-visible,
	.dismiss-all:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	@media (min-width: 1200px) {
		.row {
			grid-template-columns: minmax(0, 504fr) minmax(0, 320fr);
		}
	}
</style>
