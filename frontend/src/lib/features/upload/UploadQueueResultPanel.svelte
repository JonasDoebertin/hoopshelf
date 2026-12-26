<script lang="ts">
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import { resolve } from '$app/paths';
	import Button from '#lib/components/Button.svelte';
	import UploadSuggestionsStatus from '#lib/components/UploadSuggestionsStatus.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { UploadItem } from '#lib/stores/upload-item.svelte.js';
	import { itemsWithProblems } from './queue.js';
	import UploadQueueList from './UploadQueueList.svelte';

	type Props = {
		items: UploadItem[];
		newPatternCount: number;
		onreview: (event: MouseEvent) => void;
		onclose: () => void;
	};

	let { items, newPatternCount, onreview, onclose }: Props = $props();

	const id = $props.id();
	const problems = $derived(itemsWithProblems(items));
	const awaitsSuggestions = $derived(items.some((item) => item.awaitsSuggestions));
</script>

<section class="panel" aria-labelledby="{id}-title">
	<div class="text" role="status">
		{#if newPatternCount > 0}
			<span class="ready">
				<CircleCheck size={16} aria-hidden="true" />
				{t('upload.ready.label')}
			</span>
		{/if}
		<span class="title" id="{id}-title">
			{newPatternCount > 0
				? t('upload.queue.newPatterns', { count: newPatternCount })
				: t('upload.queue.nothingNew')}
		</span>
	</div>
	{#if newPatternCount > 0}
		<div class="actions">
			<Button type="secondary" onclick={onclose}>{t('upload.ready.later')}</Button>
			<Button href={resolve('/to-review')} onclick={onreview}>{t('upload.ready.review')}</Button>
		</div>
		<p class="note">{t('upload.queue.laterNote')}</p>
	{/if}
	{#if problems.length > 0}
		<div class="problems">
			<UploadQueueList items={problems} scrolls />
		</div>
	{/if}
	{#if awaitsSuggestions}
		<UploadSuggestionsStatus />
	{/if}
	{#if newPatternCount === 0}
		<Button type="secondary" wide onclick={onclose}>{t('upload.close')}</Button>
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

	.text {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.ready {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		color: var(--success);
		font: 700 13px/1.4 var(--font-body);
	}

	.title {
		color: var(--text);
		font: 700 18px/1.3 var(--font-heading);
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

	.problems {
		padding-top: 6px;
		border-top: 1px solid var(--border);
	}
</style>
