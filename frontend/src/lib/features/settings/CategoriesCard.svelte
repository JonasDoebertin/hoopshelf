<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
	import Check from '@lucide/svelte/icons/check';
	import Plus from '@lucide/svelte/icons/plus';
	import {
		addMissingDefaultCategories,
		type CategoryOut,
		deleteCategory,
		renameCategory
	} from '#lib/api/editing.js';
	import { ApiFailure } from '#lib/api/failure.js';
	import { errorMessage } from '#lib/api/errors.js';
	import { refreshLibrary } from '#lib/api/refresh-library.js';
	import BottomSheet from '#lib/components/BottomSheet.svelte';
	import Button from '#lib/components/Button.svelte';
	import CategoryRow from '#lib/components/CategoryRow.svelte';
	import Field from '#lib/components/Field.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { intlLocale, t } from '#lib/i18n/index.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import SettingsCard from './SettingsCard.svelte';

	type Props = {
		categories: CategoryOut[];
		/** The names of the default categories this library does not have. */
		missingDefaults: string[];
		/** A renamed or deleted category may leave a default missing, which only the server knows. */
		onchanged: () => void;
	};

	let { categories = $bindable(), missingDefaults = $bindable(), onchanged }: Props = $props();

	const NOT_FOUND = 404;

	const inPlace = new MediaQuery('min-width: 640px');

	let renaming = $state<CategoryOut | null>(null);
	let draft = $state('');
	let saving = $state(false);
	/** The error belongs to the name that failed and goes away once she changes it. */
	let failedRename = $state<{ draft: string; message: string } | null>(null);
	const renameError = $derived(
		failedRename && failedRename.draft === draft ? failedRename.message : undefined
	);

	let deleting = $state<CategoryOut | null>(null);
	let deletePromptOpen = $state(false);
	let deleteBusy = $state(false);

	let addingDefaults = $state(false);

	function failureText(failure: unknown): string {
		return errorMessage(failure instanceof ApiFailure ? failure.body : undefined);
	}

	function byName(a: CategoryOut, b: CategoryOut): number {
		return a.name.localeCompare(b.name, intlLocale(), { sensitivity: 'base' });
	}

	function startRename(category: CategoryOut) {
		renaming = category;
		draft = category.name;
		failedRename = null;
	}

	function stopRename() {
		if (saving) return;
		renaming = null;
		failedRename = null;
	}

	async function saveRename() {
		const category = renaming;
		const name = draft.trim();
		if (!category || !name || saving) return;
		if (name === category.name) {
			stopRename();
			return;
		}
		saving = true;
		try {
			const renamed = await renameCategory(category.id, name);
			categories = categories
				.map((existing) => (existing.id === renamed.id ? renamed : existing))
				.sort(byName);
			saving = false;
			stopRename();
			void refreshLibrary();
			onchanged();
		} catch (failure) {
			failedRename = { draft, message: failureText(failure) };
			saving = false;
		}
	}

	function askToDelete(category: CategoryOut) {
		stopRename();
		deleting = category;
		deletePromptOpen = true;
	}

	function forget(category: CategoryOut) {
		categories = categories.filter((existing) => existing.id !== category.id);
	}

	async function confirmDelete() {
		const category = deleting;
		if (!category || deleteBusy) return;
		deleteBusy = true;
		try {
			await deleteCategory(category.id);
			forget(category);
			void refreshLibrary();
			onchanged();
		} catch (failure) {
			if (failure instanceof ApiFailure && failure.status === NOT_FOUND) forget(category);
			toasts.show(failureText(failure), { tone: 'danger' });
		} finally {
			deleteBusy = false;
			deletePromptOpen = false;
			deleting = null;
		}
	}

	async function addDefaults() {
		if (addingDefaults) return;
		addingDefaults = true;
		const knownIds = new Set(categories.map((category) => category.id));
		try {
			const list = await addMissingDefaultCategories();
			const added = list.categories.filter((category) => !knownIds.has(category.id));
			categories = list.categories;
			missingDefaults = list.missing_defaults;
			toasts.show(t('settings.categories.defaultsAdded', { count: added.length }));
			void refreshLibrary();
		} catch (failure) {
			toasts.show(failureText(failure), { tone: 'danger' });
		} finally {
			addingDefaults = false;
		}
	}

	function renameKey(event: KeyboardEvent) {
		if (event.key === 'Enter') {
			event.preventDefault();
			void saveRename();
		}
	}
</script>

<SettingsCard
	section="categories"
	title={t('settings.categories.title')}
	text={t('settings.categories.text')}
	textOnPhone={false}
>
	{#if categories.length > 0}
		<ul class="list">
			{#each categories as category (category.id)}
				<CategoryRow
					name={category.name}
					patternCount={category.pattern_count}
					deleting={deleting?.id === category.id}
					editing={inPlace.current && renaming?.id === category.id}
					bind:draft
					error={renameError}
					{saving}
					onrename={() => startRename(category)}
					ondelete={() => askToDelete(category)}
					onsave={saveRename}
					oncancel={stopRename}
				/>
			{/each}
		</ul>
		<p class="note">{t('settings.categories.note')}</p>
	{:else}
		<p class="empty">{t('settings.categories.empty')}</p>
	{/if}
	{#if missingDefaults.length > 0}
		<div class="defaults">
			<div>
				<h3 class="defaults-title">{t('settings.categories.defaults')}</h3>
				<p class="note">
					{t('settings.categories.defaultsMissing', { names: missingDefaults.join(', ') })}
				</p>
			</div>
			<Button
				type="secondary"
				icon={Plus}
				wide={!inPlace.current}
				loading={addingDefaults}
				onclick={addDefaults}
			>
				{t('settings.categories.addDefaults', { count: missingDefaults.length })}
			</Button>
		</div>
	{/if}
</SettingsCard>

{#if renaming && !inPlace.current}
	<BottomSheet
		open
		title={t('settings.categories.renameTitle', { name: renaming.name })}
		text={renaming.pattern_count > 0
			? t('settings.categories.renameText', { count: renaming.pattern_count })
			: t('settings.categories.renameTextEmpty')}
		confirmLabel={t('settings.categories.saveName')}
		confirmIcon={Check}
		confirmDisabled={!draft.trim()}
		confirming={saving}
		onconfirm={saveRename}
		oncancel={stopRename}
	>
		<Field
			label={t('settings.categories.name')}
			bind:value={draft}
			error={renameError}
			maxlength={60}
			autocomplete="off"
			data-initial-focus
			onkeydown={renameKey}
		/>
	</BottomSheet>
{/if}

{#if deleting}
	<ConfirmPrompt
		bind:open={deletePromptOpen}
		title={t('settings.categories.deleteTitle', { name: deleting.name })}
		text={t('settings.categories.deleteText', {
			name: deleting.name,
			count: deleting.pattern_count
		})}
		confirmLabel={t('settings.categories.deleteConfirm')}
		tone="danger"
		confirming={deleteBusy}
		onconfirm={confirmDelete}
		oncancel={() => (deleting = null)}
	/>
{/if}

<style>
	.list {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		border: 1px solid var(--border);
		border-radius: 12px;
		list-style: none;
		overflow: hidden;
	}

	.note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.45 var(--font-body);
	}

	.empty {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.45 var(--font-body);
	}

	.defaults {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 24px;
		padding-top: 18px;
		border-top: 1px solid var(--border);
	}

	.defaults-title {
		margin: 0 0 4px;
		color: var(--text);
		font: 600 14px/1.3 var(--font-body);
	}

	@media (max-width: 639px) {
		.list {
			border-radius: 14px;
		}

		.defaults {
			flex-direction: column;
			align-items: stretch;
			gap: 12px;
			padding-top: 16px;
		}
	}
</style>
