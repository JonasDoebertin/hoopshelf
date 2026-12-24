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

	const readyPatternId = $derived(
		upload.phase === 'ready' ? (upload.job?.pattern_id ?? null) : null
	);
	const ready = readyPattern(() => readyPatternId);
</script>

<div class="upload-corner" data-testid="upload-corner">
	{#if upload.busy}
		<UploadProgressPanel
			filename={upload.filename ?? ''}
			job={upload.job}
			sentBytes={upload.sentBytes}
			totalBytes={upload.totalBytes}
			secondsLeft={upload.secondsLeft}
		/>
	{:else if readyPatternId !== null}
		<UploadReadyPanel
			title={upload.job?.result?.title ?? upload.filename ?? ''}
			designCount={upload.job?.result?.design_count ?? 0}
			formatCount={upload.job?.result?.format_count ?? 0}
			thumbUrl={ready.current?.cover?.thumb_url}
			thumbKind={ready.current?.cover?.kind}
			stepsAwaitingSuggestions={upload.awaitsSuggestions
				? uploadStepRows(upload.job, upload)
				: null}
			reviewHref={patternReviewPath(readyPatternId)}
			onlater={() => upload.dismiss()}
			onreview={dismissAfterFollowing}
		/>
	{:else if upload.phase === 'duplicate' && upload.existing}
		<DuplicateZipPanel
			filename={upload.filename ?? ''}
			existing={upload.existing}
			onopen={dismissAfterFollowing}
			onclose={() => upload.dismiss()}
		/>
	{:else if upload.phase === 'failed'}
		<UploadFailedBanner />
	{/if}
</div>

<style>
	.upload-corner {
		position: fixed;
		right: 24px;
		bottom: 24px;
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
