<script lang="ts">
	import FileArchive from '@lucide/svelte/icons/file-archive';
	import Minus from '@lucide/svelte/icons/minus';
	import Plus from '@lucide/svelte/icons/plus';
	import { MediaQuery } from 'svelte/reactivity';
	import IconButton from '#lib/components/IconButton.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { UploadItem } from '#lib/stores/upload-item.svelte.js';
	import { finishedCount } from './queue.js';
	import UploadQueueList from './UploadQueueList.svelte';
	import UploadQueueProgress from './UploadQueueProgress.svelte';

	type Props = {
		items: UploadItem[];
		sending: boolean;
	};

	let { items, sending }: Props = $props();

	const id = $props.id();
	const laptop = new MediaQuery('min-width: 1200px');
	let expanded = $state(false);

	const current = $derived(items.find((item) => item.unfinished));
	const shown = $derived(expanded || !current ? items : [current]);
</script>

<section class="panel" aria-labelledby="{id}-title">
	<div class="head">
		<span class="icon" aria-hidden="true">
			<FileArchive size={20} />
		</span>
		<span class="text">
			<span class="title" id="{id}-title">
				{t('upload.queue.adding', { count: items.length })}
			</span>
			<span class="summary" role="status">
				{t('upload.queue.done', { done: finishedCount(items), total: items.length })}
			</span>
		</span>
		<IconButton
			icon={expanded ? Minus : Plus}
			label={expanded ? t('upload.queue.hide') : t('upload.queue.show')}
			variant="plain"
			size={laptop.current ? 36 : 44}
			aria-expanded={expanded}
			aria-controls="{id}-list"
			onclick={() => (expanded = !expanded)}
		/>
	</div>
	<UploadQueueProgress {items} />
	<div id="{id}-list">
		<UploadQueueList items={shown} scrolls />
	</div>
	<p class="note">
		{sending ? t('upload.queue.noteWhileSending') : t('upload.progress.note')}
	</p>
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
		box-shadow: var(--shadow-md);
	}

	.head {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.icon {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 40px;
		height: 40px;
		border-radius: 10px;
		background: var(--accent-soft);
		color: var(--accent);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.title {
		color: var(--text);
		font: 600 14px/1.4 var(--font-body);
	}

	.summary,
	.note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}
</style>
