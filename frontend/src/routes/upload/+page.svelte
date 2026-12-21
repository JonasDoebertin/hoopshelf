<script lang="ts">
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import FileArchive from '@lucide/svelte/icons/file-archive';
	import { MediaQuery } from 'svelte/reactivity';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { findPatternSummary, type PatternSummary } from '#lib/api/patterns.js';
	import Button from '#lib/components/Button.svelte';
	import UploadProgressPanel from '#lib/components/UploadProgressPanel.svelte';
	import { designsInFormats, duplicateZipRows } from '#lib/components/upload-steps.js';
	import { takeChosenFiles, ZIP_ACCEPT } from '#lib/components/zip-picker.js';
	import DuplicateZipPanel from '#lib/features/upload/DuplicateZipPanel.svelte';
	import { dismissAfterFollowing } from '#lib/features/upload/dismiss-after-following.js';
	import UploadFailedBanner from '#lib/features/upload/UploadFailedBanner.svelte';
	import { formatBytes } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { upload } from '#lib/stores/upload.svelte.js';

	const tabletOrLaptop = new MediaQuery('min-width: 640px');

	let fileInput = $state<HTMLInputElement>();
	let readyPattern = $state<PatternSummary | null>(null);

	const readyPatternId = $derived(
		upload.phase === 'ready' ? (upload.job?.pattern_id ?? null) : null
	);

	$effect(() => {
		if (tabletOrLaptop.current) void goto(resolve('/'), { replaceState: true });
	});

	$effect(() => {
		const patternId = readyPatternId;
		readyPattern = null;
		if (patternId === null) return;
		let current = true;
		findPatternSummary(fetch, patternId)
			.then((pattern) => {
				if (current) readyPattern = pattern;
			})
			.catch(() => undefined);
		return () => {
			current = false;
		};
	});

	function later() {
		upload.dismiss();
		void goto(resolve('/'));
	}
</script>

{#if !tabletOrLaptop.current}
	<div class="upload-screen">
		{#if upload.busy}
			<h1 class="screen-title">{t('upload.phone.adding')}</h1>
			<UploadProgressPanel
				filename={upload.filename ?? ''}
				job={upload.job}
				sentBytes={upload.sentBytes}
				totalBytes={upload.totalBytes}
				secondsLeft={upload.secondsLeft}
				note={t('upload.phone.note')}
				collapsible={false}
				--upload-panel-width="100%"
			/>
		{:else if upload.phase === 'duplicate' && upload.existing}
			<h1 class="screen-title">{t('upload.phone.checking')}</h1>
			<UploadProgressPanel
				filename={upload.filename ?? ''}
				job={null}
				sentBytes={upload.totalBytes}
				totalBytes={upload.totalBytes}
				secondsLeft={null}
				steps={duplicateZipRows(upload.totalBytes)}
				summary={t('upload.progress.checkedAgainstLibrary', {
					size: formatBytes(upload.totalBytes)
				})}
				note={t('upload.phone.note')}
				collapsible={false}
				--upload-panel-width="100%"
			/>
			<DuplicateZipPanel
				variant="phone"
				filename={upload.filename ?? ''}
				existing={upload.existing}
				onopen={dismissAfterFollowing}
				onclose={() => upload.dismiss()}
			/>
		{:else if readyPatternId !== null}
			<section class="ready" aria-labelledby="ready-title">
				<span class="cover">
					{#if readyPattern?.cover}
						<img src={readyPattern.cover.thumb_url} alt="" />
					{:else}
						<FileArchive size={40} aria-hidden="true" />
					{/if}
				</span>
				<p class="ready-status">
					<CircleCheck size={18} aria-hidden="true" />
					{t('upload.ready.label')}
				</p>
				<h1 class="ready-title" id="ready-title">
					{upload.job?.result?.title ?? upload.filename}
				</h1>
				<p class="ready-summary">
					{t(
						'upload.ready.summary',
						designsInFormats(
							upload.job?.result?.design_count ?? 0,
							upload.job?.result?.format_count ?? 0
						)
					)}
				</p>
			</section>
			<div class="actions">
				<Button
					wide
					href={resolve('/patterns/[id]/review', { id: String(readyPatternId) })}
					onclick={dismissAfterFollowing}
				>
					{t('upload.ready.review')}
				</Button>
				<Button type="secondary" wide onclick={later}>{t('upload.ready.later')}</Button>
				<p class="caption">{t('upload.phone.laterNote')}</p>
			</div>
		{:else}
			{#if upload.phase === 'failed'}
				<UploadFailedBanner --upload-panel-width="100%" />
			{/if}
			<section class="choose" aria-labelledby="choose-title">
				<span class="choose-icon" aria-hidden="true">
					<FileArchive size={28} />
				</span>
				<h1 class="choose-title" id="choose-title">{t('upload.phone.title')}</h1>
				<p class="choose-text">{t('upload.phone.text')}</p>
				<Button wide onclick={() => fileInput?.click()}>{t('upload.dropzone.choose')}</Button>
				<input
					bind:this={fileInput}
					type="file"
					accept={ZIP_ACCEPT}
					hidden
					onchange={(event) => void upload.start(takeChosenFiles(event.currentTarget))}
				/>
				<p class="caption">{t('upload.dropzone.hint')}</p>
			</section>
		{/if}
	</div>
{/if}

<style>
	.upload-screen {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 16px;
		padding: 16px;
	}

	.upload-screen :global(.button) {
		height: 52px;
	}

	.screen-title {
		margin: 0;
		color: var(--text);
		font: 700 24px/1.3 var(--font-heading);
	}

	.choose {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 14px;
		margin: auto 0;
		padding: 24px 20px;
		border-radius: var(--radius-xl);
		background: var(--surface);
		text-align: center;
	}

	.choose-icon {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 64px;
		height: 64px;
		border-radius: var(--radius-pill);
		background: var(--accent-soft);
		color: var(--accent);
	}

	.choose-title {
		margin: 0;
		color: var(--text);
		font: 700 22px/1.3 var(--font-heading);
	}

	.choose-text {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.45 var(--font-body);
	}

	.caption {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
		text-align: center;
	}

	.ready {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 16px;
		padding-top: 8px;
		text-align: center;
	}

	.cover {
		display: flex;
		align-items: center;
		justify-content: center;
		align-self: stretch;
		height: 240px;
		overflow: hidden;
		border-radius: var(--radius-lg);
		background: var(--accent-soft);
		color: var(--accent);
	}

	.cover img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.ready-status {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		margin: 0;
		color: var(--success);
		font: 700 14px/1.3 var(--font-body);
	}

	.ready-title {
		margin: 0;
		color: var(--text);
		font: 700 26px/1.3 var(--font-heading);
		overflow-wrap: anywhere;
	}

	.ready-summary {
		margin: 0;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.actions {
		display: flex;
		flex-direction: column;
		gap: 10px;
		margin-top: auto;
	}
</style>
