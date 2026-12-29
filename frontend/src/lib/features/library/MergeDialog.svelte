<script lang="ts">
	import { untrack } from 'svelte';
	import { errorMessage } from '#lib/api/errors.js';
	import { ApiFailure } from '#lib/api/failure.js';
	import type { PatternSummary } from '#lib/api/patterns.js';
	import { mergePatterns, PATTERN_TITLE_MAX_LENGTH } from '#lib/api/sets.js';
	import DialogList from '#lib/components/DialogList.svelte';
	import DialogListRow from '#lib/components/DialogListRow.svelte';
	import Field from '#lib/components/Field.svelte';
	import TaskDialog from '#lib/features/TaskDialog.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		/** At least two. */
		patterns: PatternSummary[];
		onclose: () => void;
		onmerged: (set: PatternSummary) => void;
	};

	let { patterns, onclose, onmerged }: Props = $props();

	const id = $props.id();

	let main = $state.raw(untrack(() => patterns[0]));
	/** The title follows the chosen pattern until someone types another one. */
	let typedTitle = $state<string | null>(null);
	let working = $state(false);
	let error = $state<string | null>(null);

	const title = $derived(typedTitle ?? main.title);

	function detailOf(pattern: PatternSummary): string {
		const designs = t('pattern.designs', { count: pattern.design_count });
		if (!pattern.category) return designs;
		return t('pattern.meta', { category: pattern.category.name, designs });
	}

	async function merge() {
		working = true;
		error = null;
		try {
			onmerged(
				await mergePatterns({
					pattern_ids: patterns.map((pattern) => pattern.id),
					main_pattern_id: main.id,
					title: title.trim()
				})
			);
		} catch (failure) {
			error = failure instanceof ApiFailure ? errorMessage(failure.body) : t('error.unknown');
		} finally {
			working = false;
		}
	}
</script>

<TaskDialog
	title={t('merge.title', { count: patterns.length })}
	phoneTitle={t('merge.phoneTitle')}
	phoneSubtitle={t('merge.phoneSubtitle', { count: patterns.length })}
	confirmLabel={t('merge.confirm')}
	workingLabel={t('merge.working')}
	{working}
	disabled={title.trim() === ''}
	{error}
	onconfirm={merge}
	{onclose}
>
	<Field
		label={t('merge.titleLabel')}
		maxlength={PATTERN_TITLE_MAX_LENGTH}
		bind:value={() => title, (typed) => (typedTitle = typed)}
	/>
	<DialogList heading={t('merge.main')} role="radiogroup">
		{#each patterns as pattern (pattern.id)}
			<DialogListRow
				control="radio"
				name="{id}-main"
				title={pattern.title}
				detail={detailOf(pattern)}
				thumbUrl={pattern.cover?.thumb_url ?? null}
				thumbKind={pattern.cover?.kind}
				checked={pattern.id === main.id}
				onselect={() => (main = pattern)}
			/>
		{/each}
	</DialogList>
	<p class="note">{t('merge.note', { count: patterns.length })}</p>
</TaskDialog>

<style>
	.note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}
</style>
