<script lang="ts">
	import { tick } from 'svelte';
	import MessageSquarePlus from '@lucide/svelte/icons/message-square-plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import { DESIGN_COMMENT_MAX_LENGTH } from '#lib/api/editing.js';
	import type { components } from '#lib/api/schema.js';
	import { formatDimensions, formatNumber } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { ActionMenuItem } from './action-menu.js';
	import { companionPositions } from './companion-files.js';
	import FileRow from './FileRow.svelte';
	import Button from './Button.svelte';
	import IconButton from './IconButton.svelte';
	import StitchPreview from './StitchPreview.svelte';
	import Textarea from './Textarea.svelte';

	type DesignOut = components['schemas']['DesignOut'];
	type FileOut = components['schemas']['FileOut'];
	type TextareaInput = Event & { currentTarget: HTMLTextAreaElement };

	type Props = {
		design: DesignOut;
		headingId?: string;
		name?: string;
		flagged?: boolean;
		fileActions?: (file: FileOut) => ActionMenuItem[];
		onrename?: (name: string) => void;
		onrenamestart?: () => void;
		onrenameend?: () => void;
		comment?: string;
		/** Without it, the comment is shown as text. */
		oncomment?: (comment: string) => void;
		oncommentstart?: () => void;
		oncommentend?: () => void;
	};

	let {
		design,
		headingId,
		name = design.name,
		flagged = false,
		fileActions,
		onrename,
		onrenamestart,
		onrenameend,
		comment = design.comment,
		oncomment,
		oncommentstart,
		oncommentend
	}: Props = $props();

	let renaming = $state(false);
	let nameInput = $state<HTMLInputElement>();
	let heading = $state<HTMLElement>();
	let nameBeforeRenaming = '';
	let returnFocusAfterRenaming = false;
	let addingComment = $state(false);
	let commentField = $state<HTMLElement>();

	const size = $derived(
		design.width_mm !== null && design.height_mm !== null
			? formatDimensions(design.width_mm, design.height_mm)
			: null
	);
	const colors = $derived(
		design.color_count === null ? null : t('designItem.colors', { count: design.color_count })
	);
	const measurements = $derived([size, colors].filter(Boolean).join(' · '));
	const stitches = $derived(
		design.stitch_count === null
			? null
			: t('designItem.stitches', {
					count: design.stitch_count,
					stitches: formatNumber(design.stitch_count, 0)
				})
	);
	const files = $derived<FileOut[]>([...design.files, ...design.instructions]);
	const companions = $derived(companionPositions(design.files));

	async function startRenaming() {
		nameBeforeRenaming = name;
		renaming = true;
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
		heading?.focus();
	}

	async function addComment() {
		addingComment = true;
		await tick();
		commentField?.querySelector('textarea')?.focus();
	}

	function finishComment() {
		addingComment = false;
		oncommentend?.();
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

<article class="design-item" class:flagged aria-label={name}>
	<div class="top">
		<StitchPreview src={design.thumb_url} alt={name} size={96} variant="sunken" />
		<div class="info">
			<div class="head">
				{#if renaming}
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
				{:else}
					<h3 class="name" id={headingId} tabindex="-1" bind:this={heading}>{name}</h3>
				{/if}
				{#if onrename && !renaming}
					<IconButton
						icon={Pencil}
						label={t('designItem.rename')}
						variant="plain"
						size={36}
						onclick={startRenaming}
					/>
				{/if}
			</div>
			<p class="specs">
				{#if measurements}<span class="line">{measurements}</span>{/if}
				{#if stitches}<span class="line">{stitches}</span>{/if}
			</p>
			{#if !oncomment && design.comment}
				<p class="comment">{design.comment}</p>
			{/if}
		</div>
	</div>
	{#if oncomment}
		{#if comment || addingComment}
			<div class="comment-field" bind:this={commentField}>
				<Textarea
					label={t('designItem.comment')}
					aria-label={t('designComment.title', { design: name })}
					value={comment}
					maxlength={DESIGN_COMMENT_MAX_LENGTH}
					rows={2}
					oninput={(event: TextareaInput) => oncomment(event.currentTarget.value)}
					onfocus={() => {
						addingComment = true;
						oncommentstart?.();
					}}
					onblur={finishComment}
				/>
			</div>
		{:else}
			<span class="add-comment">
				<Button type="ghost" size="sm" icon={MessageSquarePlus} onclick={addComment}>
					{t('designItem.addComment')}
				</Button>
			</span>
		{/if}
	{/if}
	{#if files.length > 0}
		<ul class="files">
			{#each files as file (file.id)}
				<li>
					<FileRow {file} actions={fileActions?.(file)} companion={companions.get(file.id)} />
				</li>
			{/each}
		</ul>
	{/if}
</article>

<style>
	.design-item {
		display: flex;
		flex-direction: column;
		gap: 12px;
		min-width: 0;
		padding: 14px;
		border: 1px solid var(--border);
		border-radius: var(--radius-lg);
		background: var(--surface);
	}

	.design-item.flagged {
		padding: 13px;
		border: 2px solid var(--warning-border);
	}

	.top {
		display: flex;
		gap: 16px;
	}

	.info {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 8px;
		min-width: 0;
	}

	.head {
		display: flex;
		align-items: center;
		gap: 8px;
		min-height: 36px;
	}

	.name {
		flex: 1;
		min-width: 0;
		margin: 0;
		overflow-wrap: anywhere;
		color: var(--text);
		font: 700 17px/1.3 var(--font-heading);
	}

	.name-input {
		flex: 1;
		min-width: 0;
		height: 36px;
		padding: 0 10px;
		border: 1px solid var(--accent);
		border-radius: var(--radius-sm);
		outline: none;
		box-shadow: inset 0 0 0 1px var(--accent);
		color: var(--text);
		font: 700 17px/1.3 var(--font-heading);
	}

	.specs {
		display: flex;
		flex-direction: column;
		margin: 0;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.comment {
		margin: 0;
		color: var(--text);
		font: italic 400 14px/1.3 var(--font-body);
	}

	.add-comment {
		align-self: flex-start;
	}

	.files {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		list-style: none;
	}
</style>
