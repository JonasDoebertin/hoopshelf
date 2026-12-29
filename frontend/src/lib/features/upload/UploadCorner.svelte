<script lang="ts">
	import UploadProgressPanel from '#lib/components/UploadProgressPanel.svelte';
	import UploadReadyPanel from '#lib/components/UploadReadyPanel.svelte';
	import { uploadStepRows } from '#lib/components/upload-steps.js';
	import { patternReviewPath } from '#lib/navigation.js';
	import { upload } from '#lib/stores/upload.svelte.js';
	import DuplicateZipPanel from './DuplicateZipPanel.svelte';
	import { dismissAfterFollowing } from './dismiss-after-following.js';
	import { readyPattern } from './ready-pattern.svelte.js';
	import UploadFailedBanner from './UploadFailedBanner.svelte';
	import UploadQueuePanel from './UploadQueuePanel.svelte';
	import UploadQueueResultPanel from './UploadQueueResultPanel.svelte';

	const single = $derived(upload.single);
	const readyPatternId = $derived(single?.phase === 'ready' ? single.patternId : null);
	const ready = readyPattern(() => readyPatternId);
</script>

<div class="upload-corner" data-testid="upload-corner">
	{#if single?.unfinished}
		<UploadProgressPanel
			filename={single.filename}
			job={single.job}
			sentBytes={single.sentBytes}
			totalBytes={single.totalBytes}
			secondsLeft={single.secondsLeft}
		/>
	{:else if single && readyPatternId !== null}
		<UploadReadyPanel
			title={single.job?.result?.title ?? single.filename}
			designCount={single.job?.result?.design_count ?? 0}
			formatCount={single.job?.result?.format_count ?? 0}
			thumbUrl={ready.current?.cover?.thumb_url}
			thumbKind={ready.current?.cover?.kind}
			stepsAwaitingSuggestions={single.awaitsSuggestions
				? uploadStepRows(single.job, single)
				: null}
			reviewHref={patternReviewPath(readyPatternId)}
			onlater={() => upload.dismiss()}
			onreview={dismissAfterFollowing}
		/>
	{:else if single?.phase === 'duplicate' && single.duplicate}
		<DuplicateZipPanel
			filename={single.filename}
			existing={single.duplicate.existing}
			uploadedAt={single.duplicate.uploaded_at}
			onopen={dismissAfterFollowing}
			onclose={() => upload.dismiss()}
		/>
	{:else if single?.phase === 'failed'}
		<UploadFailedBanner item={single} onclose={() => upload.dismiss()} />
	{:else if upload.busy}
		<UploadQueuePanel items={upload.items} sending={upload.sending} />
	{:else if upload.items.length > 0}
		<UploadQueueResultPanel
			items={upload.items}
			newPatternCount={upload.newPatternCount}
			onreview={dismissAfterFollowing}
			onclose={() => upload.dismiss()}
		/>
	{/if}
</div>

<style>
	.upload-corner {
		position: fixed;
		right: 24px;
		bottom: calc(24px + var(--bottom-bar-height, 0px));
		z-index: 40;
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		max-width: calc(100vw - 48px);
		pointer-events: none;
	}

	.upload-corner > :global(*) {
		pointer-events: auto;
	}
</style>
