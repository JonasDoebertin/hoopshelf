<script lang="ts">
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import FileArchive from '@lucide/svelte/icons/file-archive';
	import { t } from '#lib/i18n/index.svelte.js';
	import Button from './Button.svelte';
	import UploadSuggestionsStatus from './UploadSuggestionsStatus.svelte';
	import { designsInFormats, type UploadStepRow } from './upload-steps.js';
	import { THUMB_MAX_PX } from './image-size.js';

	type Props = {
		title: string;
		designCount: number;
		formatCount: number;
		reviewHref: string;
		thumbUrl?: string | null;
		thumbKind?: 'photo' | 'stitch';
		/** The steps of the upload while its AI suggestions are still on their way. */
		stepsAwaitingSuggestions?: UploadStepRow[] | null;
		onlater: () => void;
		onreview?: (event: MouseEvent) => void;
	};

	let {
		title,
		designCount,
		formatCount,
		reviewHref,
		thumbUrl = null,
		thumbKind = 'photo',
		stepsAwaitingSuggestions = null,
		onlater,
		onreview
	}: Props = $props();

	const id = $props.id();
</script>

<section class="panel" role="status" aria-labelledby="{id}-label {id}-title">
	<div class="head">
		<span class="thumb" class:stitch={thumbUrl && thumbKind === 'stitch'}>
			{#if thumbUrl}
				<img src={thumbUrl} alt={title} width={THUMB_MAX_PX} height={THUMB_MAX_PX} />
			{:else}
				<FileArchive size={24} aria-hidden="true" />
			{/if}
		</span>
		<span class="text">
			<span class="status" id="{id}-label">
				<CircleCheck size={16} aria-hidden="true" />
				{t('upload.ready.label')}
			</span>
			<span class="title" id="{id}-title">{title}</span>
			<span class="summary">
				{t('upload.ready.summary', designsInFormats(designCount, formatCount))}
			</span>
		</span>
	</div>
	<div class="actions">
		<Button type="secondary" onclick={onlater}>{t('upload.ready.later')}</Button>
		<Button href={reviewHref} onclick={onreview}>{t('upload.ready.review')}</Button>
	</div>
	<p class="note">{t('upload.ready.note')}</p>
	{#if stepsAwaitingSuggestions}
		<UploadSuggestionsStatus steps={stepsAwaitingSuggestions} />
	{/if}
</section>

<style>
	.panel {
		display: flex;
		flex-direction: column;
		gap: 14px;
		width: 360px;
		max-width: 100%;
		padding: 20px;
		border: 1px solid var(--border);
		border-radius: var(--radius-lg);
		background: var(--surface);
		box-shadow: var(--shadow-lg);
	}

	.head {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.thumb {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 56px;
		height: 56px;
		overflow: hidden;
		border-radius: 10px;
		background: var(--accent-soft);
		color: var(--accent);
	}

	.thumb.stitch {
		padding: 4px;
	}

	.thumb img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.status {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		color: var(--success);
		font: 700 13px/1.4 var(--font-body);
	}

	.title {
		overflow: hidden;
		color: var(--text);
		font: 700 18px/1.3 var(--font-heading);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.summary {
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.actions {
		display: flex;
		gap: 10px;
	}

	.actions > :global(.button) {
		flex: 1 1 0;
	}

	.note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}
</style>
