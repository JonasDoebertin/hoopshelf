<script lang="ts">
	import { SvelteSet } from 'svelte/reactivity';
	import type { PatternSummary } from '#lib/api/patterns.js';
	import type { components } from '#lib/api/schema.js';
	import ChoiceRow from '#lib/components/ChoiceRow.svelte';
	import DialogList from '#lib/components/DialogList.svelte';
	import DialogListRow from '#lib/components/DialogListRow.svelte';
	import TaskDialog from '#lib/features/TaskDialog.svelte';
	import { formatDimensions } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import { newPatterns, splitChoices, takeOutProblem, type SplitChoice } from './split-choice.js';

	type DesignOut = components['schemas']['DesignOut'];

	type Props = {
		editor: Editor;
		onclose: () => void;
		/** The set is gone, every design went into one of the new patterns. */
		onsplit: (patterns: PatternSummary[]) => void;
		/** The set keeps the rest of its designs. */
		ontakenout: (pattern: PatternSummary) => void;
	};

	let { editor, onclose, onsplit, ontakenout }: Props = $props();

	const id = $props.id();
	const takenOut = new SvelteSet<number>();

	let picked = $state<SplitChoice | null>(null);
	let working = $state(false);
	let error = $state<string | null>(null);

	const pattern = $derived(editor.pattern);
	const choices = $derived(splitChoices(pattern));
	const choice = $derived(picked ?? choices[0]);
	const created = $derived(choice === 'take-out' ? [] : newPatterns(pattern, choice));
	const hint = $derived.by(() => {
		switch (choice === 'take-out' ? takeOutProblem(pattern, takenOut) : null) {
			case 'nothing-ticked':
				return t('split.tickOne');
			case 'everything-ticked':
				return t('split.leaveOne');
			default:
				return null;
		}
	});

	function choiceTexts(option: SplitChoice): { label: string; detail: string } {
		switch (option) {
			case 'zip': {
				const patterns = t('library.patterns', { count: pattern.designs_by_zip.length });
				return { label: t('split.zip'), detail: t('split.zipDetail', { patterns }) };
			}
			case 'motif': {
				const patterns = t('library.patterns', { count: pattern.motifs.length });
				return { label: t('split.motif'), detail: t('split.motifDetail', { patterns }) };
			}
			case 'design':
				return {
					label: t('split.design'),
					detail: t('library.patterns', { count: pattern.designs.length })
				};
			case 'take-out':
				return { label: t('split.takeOut'), detail: t('split.takeOutDetail') };
		}
	}

	function sizeOf({ width_mm, height_mm, formats }: DesignOut): string {
		if (width_mm === null || height_mm === null) return formats.join(', ');
		return formatDimensions(width_mm, height_mm);
	}

	function pick(option: SplitChoice) {
		error = null;
		picked = option;
	}

	function toggle(designId: number) {
		error = null;
		if (!takenOut.delete(designId)) takenOut.add(designId);
	}

	async function create() {
		const groups =
			choice === 'take-out' ? [[...takenOut]] : created.map(({ designIds }) => designIds);
		working = true;
		error = null;
		const outcome = await editor.split(groups, choice === 'zip' ? 'zips' : 'designs');
		working = false;
		if ('error' in outcome) error = outcome.error;
		else if (outcome.remaining) ontakenout(outcome.patterns[0]);
		else onsplit(outcome.patterns);
	}
</script>

<TaskDialog
	title={t('split.title', { title: editor.title })}
	phoneTitle={t('split.phoneTitle')}
	phoneSubtitle={editor.title}
	confirmLabel={choice === 'take-out'
		? t('split.createOne')
		: t('split.create', { count: created.length })}
	workingLabel={t('split.working')}
	{working}
	disabled={hint !== null}
	{hint}
	{error}
	onconfirm={create}
	{onclose}
>
	<div class="choices" role="radiogroup" aria-label={t('split.by')}>
		{#each choices as option (option)}
			<ChoiceRow
				name="{id}-choice"
				{...choiceTexts(option)}
				selected={option === choice}
				onselect={() => pick(option)}
			/>
		{/each}
	</div>
	{#if choice === 'take-out'}
		<DialogList
			heading={t('split.designsToTakeOut')}
			count={t('split.tickedCount', { count: takenOut.size, total: pattern.designs.length })}
			role="group"
		>
			{#each pattern.designs as design (design.id)}
				<DialogListRow
					control="checkbox"
					title={editor.designName(design.id)}
					detail={sizeOf(design)}
					thumbUrl={design.thumb_url}
					checked={takenOut.has(design.id)}
					onselect={() => toggle(design.id)}
				/>
			{/each}
		</DialogList>
		<p class="note">{t('split.takeOutNote')}</p>
	{:else}
		<DialogList heading={t('split.newPatterns')}>
			{#each created as entry (entry.designIds[0])}
				<DialogListRow
					title={entry.title}
					detail={t('pattern.designs', { count: entry.designIds.length })}
					thumbUrl={entry.thumbUrl}
				/>
			{/each}
		</DialogList>
		<p class="note">{t('split.note')}</p>
	{/if}
</TaskDialog>

<style>
	.choices {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}
</style>
