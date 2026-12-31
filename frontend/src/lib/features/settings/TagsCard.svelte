<script lang="ts">
	import { tick } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import Check from '@lucide/svelte/icons/check';
	import {
		deleteTag,
		mergeTag,
		renameTag,
		TAG_NAME_MAX_LENGTH,
		type TagOut
	} from '#lib/api/editing.js';
	import { ApiFailure } from '#lib/api/failure.js';
	import { errorMessage } from '#lib/api/errors.js';
	import { refreshLibrary } from '#lib/api/refresh-library.js';
	import BottomSheet from '#lib/components/BottomSheet.svelte';
	import Button from '#lib/components/Button.svelte';
	import Field from '#lib/components/Field.svelte';
	import TagRow from '#lib/components/TagRow.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import { byName, matchesFilter, tagKey } from './names.js';
	import SettingsCard from './SettingsCard.svelte';

	type Props = {
		tags: TagOut[];
		/** Asks for the tags again, as another tab may have changed them too. */
		onchanged: () => void;
	};

	let { tags = $bindable(), onchanged }: Props = $props();

	const NOT_FOUND = 404;
	const CONFLICT = 409;
	/** Up to this many tags need no filter, and a card starts with this many. */
	const SHORT_LIST_LENGTH = 10;

	const inPlace = new MediaQuery('min-width: 640px');

	let filter = $state('');
	let showsAll = $state(false);
	/** The tag she changed last stays in view under its new name, until she filters again. */
	let keptInViewId = $state<number | null>(null);
	let list = $state<HTMLElement>();

	const filtering = $derived(filter.trim() !== '');
	const showsFilter = $derived(tags.length > SHORT_LIST_LENGTH || filter !== '');
	const shownTags = $derived(tags.filter(isShown));

	let renamingId = $state<number | null>(null);
	const renaming = $derived(tags.find((tag) => tag.id === renamingId) ?? null);
	let draft = $state('');
	let saving = $state(false);
	/** The error belongs to the name that failed and goes away once she changes it. */
	let failedRename = $state<{ draft: string; message: string } | null>(null);
	const mergeTarget = $derived.by(() => {
		const key = tagKey(draft);
		return tags.find((tag) => tag.id !== renamingId && tagKey(tag.name) === key) ?? null;
	});
	const mergeHint = $derived(
		renaming && mergeTarget
			? t('settings.tags.exists', {
					existing: mergeTarget.name,
					theirs: t('settings.tags.existsTheirs', { count: mergeTarget.pattern_count }),
					count: renaming.pattern_count,
					name: renaming.name
				})
			: undefined
	);
	const renameError = $derived(
		failedRename && failedRename.draft === draft ? failedRename.message : undefined
	);

	let deleting = $state<TagOut | null>(null);
	let deletePromptOpen = $state(false);
	let deleteBusy = $state(false);

	function isShown(tag: TagOut, index: number): boolean {
		if (tag.id === keptInViewId || tag.id === renamingId) return true;
		if (filtering) return matchesFilter(tag.name, filter);
		return showsAll || !inPlace.current || index < SHORT_LIST_LENGTH;
	}

	function isStatus(failure: unknown, status: number): boolean {
		return failure instanceof ApiFailure && failure.status === status;
	}

	function failureText(failure: unknown): string {
		return errorMessage(failure instanceof ApiFailure ? failure.body : undefined);
	}

	async function showAll() {
		const firstNew = tags.find((tag) => !shownTags.includes(tag));
		showsAll = true;
		await tick();
		const row = firstNew && list?.children[tags.indexOf(firstNew)];
		row?.querySelector('button')?.focus({ preventScroll: true });
	}

	function startRename(tag: TagOut) {
		if (saving) return;
		renamingId = tag.id;
		draft = tag.name;
		failedRename = null;
	}

	function stopRename() {
		if (saving) return;
		renamingId = null;
		failedRename = null;
	}

	async function saveRename() {
		const tag = renaming;
		const target = mergeTarget;
		const name = draft.trim();
		if (!tag || !name || saving) return;
		if (name === tag.name) {
			stopRename();
			return;
		}
		saving = true;
		try {
			const saved = target ? await mergeTag(tag.id, target.id) : await renameTag(tag.id, name);
			tags = [
				...tags.filter((existing) => existing.id !== tag.id && existing.id !== saved.id),
				saved
			].sort(byName);
			keptInViewId = saved.id;
			saving = false;
			stopRename();
			if (target) {
				toasts.show(t('settings.tags.merged', { name: tag.name, existing: saved.name }));
			}
			void refreshLibrary();
			onchanged();
		} catch (failure) {
			failedRename = { draft, message: failureText(failure) };
			saving = false;
			if (isStatus(failure, NOT_FOUND)) {
				toasts.show(failureText(failure), { tone: 'danger' });
				stopRename();
			}
			if (isStatus(failure, NOT_FOUND) || isStatus(failure, CONFLICT)) onchanged();
		}
	}

	function askToDelete(tag: TagOut) {
		stopRename();
		deleting = tag;
		deletePromptOpen = true;
	}

	function forget(tag: TagOut) {
		tags = tags.filter((existing) => existing.id !== tag.id);
	}

	async function confirmDelete() {
		const tag = deleting;
		if (!tag || deleteBusy) return;
		deleteBusy = true;
		try {
			await deleteTag(tag.id);
			forget(tag);
			void refreshLibrary();
			onchanged();
		} catch (failure) {
			if (isStatus(failure, NOT_FOUND)) forget(tag);
			toasts.show(failureText(failure), { tone: 'danger' });
		} finally {
			deleteBusy = false;
			deletePromptOpen = false;
			deleting = null;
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
	section="tags"
	title={t('settings.tags.title')}
	text={tags.length > 0 ? t('settings.tags.text') : t('settings.tags.empty')}
	textOnPhone={tags.length === 0}
>
	{#if tags.length > 0}
		<div class="tags">
			{#if showsFilter}
				<Field
					kind="search"
					outlined
					label={t('settings.tags.filter')}
					placeholder={t('settings.tags.filter')}
					bind:value={filter}
					maxlength={TAG_NAME_MAX_LENGTH}
					autocomplete="off"
					oninput={() => (keptInViewId = null)}
					onclear={() => {
						filter = '';
						keptInViewId = null;
					}}
				/>
			{/if}
			{#if shownTags.length > 0}
				<ul class="list" bind:this={list}>
					{#each shownTags as tag (tag.id)}
						<TagRow
							name={tag.name}
							patternCount={tag.pattern_count}
							deleting={deleting?.id === tag.id}
							editing={inPlace.current && renamingId === tag.id}
							bind:draft
							maxlength={TAG_NAME_MAX_LENGTH}
							error={renameError}
							{mergeHint}
							{saving}
							onrename={() => startRename(tag)}
							ondelete={() => askToDelete(tag)}
							onsave={saveRename}
							oncancel={stopRename}
						/>
					{/each}
				</ul>
				{#if !filtering && shownTags.length < tags.length}
					<div>
						<Button type="secondary" onclick={showAll}>
							{t('settings.tags.showAll', { count: tags.length })}
						</Button>
					</div>
				{/if}
				<p class="note">{t('settings.tags.note')}</p>
			{:else}
				<p class="no-match" role="status">{t('settings.tags.noMatch')}</p>
			{/if}
		</div>
	{/if}
</SettingsCard>

{#if renaming && !inPlace.current}
	<BottomSheet
		open
		title={t('settings.tags.renameTitle', { name: renaming.name })}
		text={t('settings.tags.renameText', { count: renaming.pattern_count })}
		confirmLabel={mergeTarget ? t('settings.tags.mergeTags') : t('settings.tags.saveName')}
		confirmIcon={Check}
		confirmDisabled={!draft.trim()}
		confirming={saving}
		onconfirm={saveRename}
		oncancel={stopRename}
	>
		<Field
			label={t('settings.tags.name')}
			bind:value={draft}
			error={renameError}
			hint={mergeHint}
			maxlength={TAG_NAME_MAX_LENGTH}
			autocomplete="off"
			data-initial-focus
			onkeydown={renameKey}
		/>
	</BottomSheet>
{/if}

{#if deleting}
	<ConfirmPrompt
		bind:open={deletePromptOpen}
		title={t('settings.tags.deleteTitle', { name: deleting.name })}
		text={t('settings.tags.deleteText', { count: deleting.pattern_count })}
		confirmLabel={t('settings.tags.deleteConfirm')}
		tone="danger"
		confirming={deleteBusy}
		onconfirm={confirmDelete}
		oncancel={() => (deleting = null)}
	/>
{/if}

<style>
	.tags {
		display: flex;
		flex-direction: column;
		gap: 18px;
	}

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

	.no-match {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.45 var(--font-body);
	}

	@media (max-width: 639px) {
		.tags {
			gap: 10px;
		}

		.list {
			border-radius: 14px;
		}
	}
</style>
