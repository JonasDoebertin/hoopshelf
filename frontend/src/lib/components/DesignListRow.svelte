<script lang="ts">
	import { tick, untrack, type Snippet } from 'svelte';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import ActionMenu from './ActionMenu.svelte';
	import type { ActionMenuItem } from './action-menu.js';
	import StitchPreview from './StitchPreview.svelte';

	type DesignOut = components['schemas']['DesignOut'];

	type Props = {
		design: DesignOut;
		name: string;
		/** The measurements, or what needs a look when `flagged`. */
		note: string;
		flagged?: boolean;
		headingId?: string;
		/** The id of the file list, for a control elsewhere that opens it. */
		filesId?: string;
		/** Chips: one per format, click a chip to act on its file. Collapsible: tap to show the files. */
		layout: 'chips' | 'collapsible';
		/** The chips stand below the name across the row instead of beside it. */
		chipsBelow?: boolean;
		expanded?: boolean;
		renaming?: boolean;
		actions?: ActionMenuItem[];
		chips?: Snippet;
		files?: Snippet;
		onrename?: (name: string) => void;
		onrenamestart?: () => void;
		onrenameend?: () => void;
	};

	let {
		design,
		name,
		note,
		flagged = false,
		headingId,
		filesId: givenFilesId,
		layout,
		chipsBelow = false,
		expanded = $bindable(false),
		renaming = $bindable(false),
		actions,
		chips,
		files,
		onrename,
		onrenamestart,
		onrenameend
	}: Props = $props();

	const id = $props.id();
	const filesId = $derived(givenFilesId ?? `${id}-files`);
	let nameInput = $state<HTMLInputElement>();
	let heading = $state<HTMLElement>();
	let nameBeforeRenaming = '';
	let returnFocusAfterRenaming = false;

	$effect(() => {
		if (renaming) untrack(() => void beginRenaming());
	});

	async function beginRenaming() {
		nameBeforeRenaming = name;
		onrenamestart?.();
		await tick();
		nameInput?.select();
	}

	async function finishRenaming() {
		renaming = false;
		onrenameend?.();
		if (!returnFocusAfterRenaming) return;
		returnFocusAfterRenaming = false;
		await tick();
		(heading?.querySelector('button') ?? heading)?.focus();
	}

	/** Enter and Escape end the renaming from the keyboard, so focus goes back to the name. */
	function onkeydown(event: KeyboardEvent) {
		if (event.key !== 'Enter' && event.key !== 'Escape') return;
		event.preventDefault();
		if (event.key === 'Escape') onrename?.(nameBeforeRenaming);
		returnFocusAfterRenaming = true;
		nameInput?.blur();
	}
</script>

{#snippet text()}
	<span class="text">
		<span class="name">{name}</span>
		<span class="note" class:issue={flagged}>{note}</span>
	</span>
{/snippet}

<article
	class="design-list-row {layout}"
	class:flagged
	class:chips-below={chipsBelow}
	class:expanded={expanded && files}
	aria-label={name}
>
	<div class="head">
		{#if renaming}
			<StitchPreview src={design.thumb_url} alt={name} size={48} variant="sunken" />
			<input
				bind:this={nameInput}
				class="name-input"
				type="text"
				aria-label={t('designItem.rename')}
				value={name}
				oninput={(event) => onrename?.(event.currentTarget.value)}
				onblur={finishRenaming}
				{onkeydown}
			/>
		{:else if layout === 'collapsible'}
			<h3 class="heading" id={headingId} tabindex="-1" bind:this={heading}>
				<button
					type="button"
					class="toggle"
					aria-expanded={expanded}
					aria-controls={expanded ? filesId : undefined}
					onclick={() => (expanded = !expanded)}
				>
					<StitchPreview src={design.thumb_url} size={48} variant="sunken" />
					{@render text()}
					<ChevronDown class="chevron" size={20} aria-hidden="true" />
				</button>
			</h3>
		{:else}
			<StitchPreview src={design.thumb_url} alt={name} size={48} variant="sunken" />
			<span class="text">
				<h3 class="heading" id={headingId} tabindex="-1" bind:this={heading}>
					{#if onrename}
						<button
							type="button"
							class="name rename touch-target"
							title={t('designItem.rename')}
							onclick={() => (renaming = true)}
						>
							{name}
						</button>
					{:else}
						<span class="name">{name}</span>
					{/if}
				</h3>
				<span class="note" class:issue={flagged}>{note}</span>
			</span>
		{/if}
		{#if layout === 'chips' && chips && !chipsBelow && !renaming}
			<span class="chip-list">{@render chips()}</span>
		{/if}
		{#if actions && (layout === 'chips' || expanded)}
			<ActionMenu items={actions} label={t('designList.actions', { design: name })} />
		{/if}
	</div>
	{#if layout === 'chips' && chips && chipsBelow}
		<div class="chip-list">{@render chips()}</div>
	{/if}
	{#if files && expanded}
		<div class="files" id={filesId}>{@render files()}</div>
	{/if}
</article>

<style>
	.design-list-row {
		display: flex;
		flex-direction: column;
		min-width: 0;
		border: 1px solid var(--border);
		border-radius: 12px;
		background: var(--surface);
	}

	.flagged {
		border: 2px solid var(--warning-border);
	}

	.head {
		display: flex;
		align-items: center;
		gap: 12px;
		min-height: 62px;
		padding: 0 6px 0 8px;
	}

	.flagged .head {
		min-height: 60px;
		padding: 0 5px 0 7px;
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.heading {
		margin: 0;
		font: inherit;
	}

	.heading:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.name {
		overflow: hidden;
		color: var(--text);
		font: 700 15px/1.3 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.rename {
		display: block;
		max-width: 100%;
		min-height: 24px;
		padding: 0;
		border: 0;
		border-radius: 4px;
		background: transparent;
		text-align: left;
		cursor: text;
	}

	.rename:hover {
		text-decoration: underline dotted;
	}

	.rename:focus-visible,
	.toggle:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.note {
		overflow: hidden;
		color: var(--text-muted);
		font: 400 12px/1.35 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.note.issue {
		color: var(--warning);
		font-weight: 600;
	}

	.name-input {
		flex: 1;
		min-width: 0;
		height: 40px;
		padding: 0 10px;
		border: 1px solid var(--accent);
		border-radius: var(--radius-sm);
		outline: none;
		box-shadow: inset 0 0 0 1px var(--accent);
		color: var(--text);
		font: 700 16px/1.3 var(--font-body);
	}

	.chip-list {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		gap: 6px;
	}

	/* The border is part of the 8 px around the row. */
	.chips-below {
		padding-bottom: 7px;
	}

	.chips-below .head {
		padding: 7px 5px 8px 7px;
	}

	.chips-below .name {
		display: -webkit-box;
		overflow-wrap: anywhere;
		white-space: normal;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
	}

	.chips-below .chip-list {
		justify-content: flex-start;
		padding: 0 7px;
	}

	.chips-below .files {
		padding: 8px 4px 0 0;
	}

	.chips-below.flagged {
		padding-bottom: 6px;
	}

	.chips-below.flagged .head {
		padding: 6px 4px 8px 6px;
	}

	.chips-below.flagged .chip-list {
		padding: 0 6px;
	}

	.collapsible .heading {
		flex: 1;
		min-width: 0;
	}

	.toggle {
		display: flex;
		align-items: center;
		gap: 12px;
		width: 100%;
		min-height: 60px;
		padding: 0;
		border: 0;
		background: transparent;
		color: inherit;
		text-align: left;
		cursor: pointer;
	}

	.toggle :global(.chevron) {
		flex-shrink: 0;
		margin-right: 4px;
		color: var(--text-muted);
	}

	.toggle[aria-expanded='true'] :global(.chevron) {
		transform: rotate(180deg);
	}

	.files {
		display: flex;
		flex-direction: column;
		padding: 0 4px 6px 10px;
	}

	@media (prefers-reduced-motion: no-preference) {
		.toggle :global(.chevron) {
			transition: transform 120ms ease;
		}
	}
</style>
