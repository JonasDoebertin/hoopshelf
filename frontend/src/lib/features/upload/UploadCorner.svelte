<script lang="ts">
	import UploadProgressPanel from '#lib/components/UploadProgressPanel.svelte';
	import UploadReadyPanel from '#lib/components/UploadReadyPanel.svelte';
	import { patternReviewPath } from '#lib/navigation.js';
	import { upload } from '#lib/stores/upload.svelte.js';
	import DuplicateZipDialog from './DuplicateZipDialog.svelte';
	import { leaveUploadFor } from './leave-for.js';
	import UploadFailedBanner from './UploadFailedBanner.svelte';

	const readyPatternId = $derived(
		upload.phase === 'ready' ? (upload.job?.pattern_id ?? null) : null
	);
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
			reviewHref={patternReviewPath(readyPatternId)}
			onlater={() => upload.dismiss()}
			onreview={(event: MouseEvent) => leaveUploadFor(patternReviewPath(readyPatternId), event)}
		/>
	{:else if upload.phase === 'failed'}
		<UploadFailedBanner />
	{/if}
</div>
<DuplicateZipDialog />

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
