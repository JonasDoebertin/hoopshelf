<script lang="ts">
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import FileArchive from '@lucide/svelte/icons/file-archive';
	import { MediaQuery } from 'svelte/reactivity';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import Button from '#lib/components/Button.svelte';
	import UploadProgressPanel from '#lib/components/UploadProgressPanel.svelte';
	import { THUMB_MAX_PX } from '#lib/components/image-size.js';
	import UploadSuggestionsStatus from '#lib/components/UploadSuggestionsStatus.svelte';
	import {
		designsInFormats,
		duplicateZipRows,
		uploadStepRows
	} from '#lib/components/upload-steps.js';
	import { takeChosenFiles, ZIP_ACCEPT } from '#lib/components/zip-picker.js';
	import DuplicateZipPanel from '#lib/features/upload/DuplicateZipPanel.svelte';
	import { dismissAfterFollowing } from '#lib/features/upload/dismiss-after-following.js';
	import { readyPattern } from '#lib/features/upload/ready-pattern.svelte.js';
	import { finishedCount, itemsWithProblems } from '#lib/features/upload/queue.js';
	import UploadFailedBanner from '#lib/features/upload/UploadFailedBanner.svelte';
	import UploadQueueList from '#lib/features/upload/UploadQueueList.svelte';
	import UploadQueueProgress from '#lib/features/upload/UploadQueueProgress.svelte';
	import { formatBytes } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { upload } from '#lib/stores/upload.svelte.js';

	const tabletOrLaptop = new MediaQuery('min-width: 640px');

	let fileInput = $state<HTMLInputElement>();
	let stepsShown = $state(false);

	const single = $derived(upload.single);
	const readyPatternId = $derived(single?.phase === 'ready' ? single.patternId : null);
	const problems = $derived(itemsWithProblems(upload.items));
	const ready = readyPattern(() => readyPatternId);

	const PREVIEW_SLOTS = 4;
	const designPreviews = $derived.by(() => {
		const designs = (ready.current?.designs ?? []).filter((design) => design.thumb_url);
		if (designs.length <= PREVIEW_SLOTS) return { shown: designs, more: 0 };
		const shown = designs.slice(0, PREVIEW_SLOTS - 1);
		return { shown, more: designs.length - shown.length };
	});

	$effect(() => {
		if (tabletOrLaptop.current) void goto(resolve('/'), { replace: true });
	});

	function later() {
		upload.dismiss();
		void goto(resolve('/'));
	}
</script>

{#snippet zipPicker()}
	<input
		bind:this={fileInput}
		type="file"
		accept={ZIP_ACCEPT}
		multiple
		hidden
		onchange={(event) => void upload.start(takeChosenFiles(event.currentTarget))}
	/>
{/snippet}

{#if !tabletOrLaptop.current}
	<div class="upload-screen">
		{#if single?.unfinished}
			<h1 class="screen-title">{t('upload.phone.adding')}</h1>
			<UploadProgressPanel
				filename={single.filename}
				job={single.job}
				sentBytes={single.sentBytes}
				totalBytes={single.totalBytes}
				secondsLeft={single.secondsLeft}
				note={t('upload.phone.note')}
				collapsible={false}
				--upload-panel-width="100%"
			/>
		{:else if single?.phase === 'duplicate' && single.duplicate}
			<h1 class="screen-title">{t('upload.phone.checking')}</h1>
			<UploadProgressPanel
				filename={single.filename}
				job={null}
				sentBytes={single.totalBytes}
				totalBytes={single.totalBytes}
				secondsLeft={null}
				steps={duplicateZipRows(single.totalBytes)}
				summary={t('upload.progress.checkedAgainstLibrary', {
					size: formatBytes(single.totalBytes)
				})}
				note={t('upload.phone.note')}
				collapsible={false}
				--upload-panel-width="100%"
			/>
			<DuplicateZipPanel
				variant="phone"
				filename={single.filename}
				existing={single.duplicate.existing}
				uploadedAt={single.duplicate.uploaded_at}
				onopen={dismissAfterFollowing}
				onclose={() => upload.dismiss()}
			/>
		{:else if single && readyPatternId !== null}
			<section class="ready" role="status" aria-labelledby="ready-title">
				<span class="cover">
					{#if ready.current?.cover}
						<img
							src={ready.current.cover.thumb_url}
							alt={single.job?.result?.title ?? single.filename}
							width={THUMB_MAX_PX}
							height={THUMB_MAX_PX}
						/>
					{:else}
						<FileArchive size={40} aria-hidden="true" />
					{/if}
				</span>
				<p class="ready-status">
					<CircleCheck size={18} aria-hidden="true" />
					{t('upload.ready.label')}
				</p>
				<h1 class="ready-title" id="ready-title">
					{single.job?.result?.title ?? single.filename}
				</h1>
				<p class="ready-summary">
					{t(
						'upload.ready.summary',
						designsInFormats(
							single.job?.result?.design_count ?? 0,
							single.job?.result?.format_count ?? 0
						)
					)}
				</p>
				{#if designPreviews.shown.length > 0}
					<ul class="previews" aria-hidden="true">
						{#each designPreviews.shown as design (design.id)}
							<li class="preview">
								<img
									src={design.thumb_url}
									alt=""
									loading="lazy"
									width={THUMB_MAX_PX}
									height={THUMB_MAX_PX}
								/>
							</li>
						{/each}
						{#if designPreviews.more > 0}
							<li class="preview more">+{designPreviews.more}</li>
						{/if}
					</ul>
				{/if}
				{#if single.awaitsSuggestions}
					<div class="suggestions-status">
						<UploadSuggestionsStatus
							steps={uploadStepRows(single.job, single)}
							bind:stepsShown
							toggleSize={44}
							--suggestions-status-gap="16px"
							--suggestions-status-font-size="14px"
						/>
					</div>
				{/if}
			</section>
			<div
				class="actions"
				class:pinned={single.awaitsSuggestions}
				class:divided={single.awaitsSuggestions && stepsShown}
			>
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
		{:else if upload.busy}
			<h1 class="screen-title">{t('upload.queue.adding', { count: upload.items.length })}</h1>
			<div class="add-more">
				<Button type="secondary" wide onclick={() => fileInput?.click()}>
					{t('upload.phone.addMore')}
				</Button>
				{@render zipPicker()}
			</div>
			<section class="queue" aria-label={t('upload.queue.adding', { count: upload.items.length })}>
				<p class="queue-summary" role="status">
					{t('upload.queue.done', {
						done: finishedCount(upload.items),
						total: upload.items.length
					})}
				</p>
				<UploadQueueProgress items={upload.items} />
				<UploadQueueList items={upload.items} />
				<p class="queue-note">
					{upload.sending ? t('upload.phone.noteWhileSending') : t('upload.phone.note')}
				</p>
			</section>
		{:else if upload.items.length > 1}
			<section class="ready" aria-labelledby="result-title">
				<div class="result-text" role="status">
					{#if upload.newPatternCount > 0}
						<p class="ready-status">
							<CircleCheck size={18} aria-hidden="true" />
							{t('upload.ready.label')}
						</p>
					{/if}
					<h1 class="ready-title" id="result-title">
						{upload.newPatternCount > 0
							? t('upload.queue.newPatterns', { count: upload.newPatternCount })
							: t('upload.queue.nothingNew')}
					</h1>
				</div>
				{#if problems.length > 0}
					<div class="queue problems">
						<UploadQueueList items={problems} />
					</div>
				{/if}
				{#if upload.items.some((item) => item.awaitsSuggestions)}
					<div class="suggestions-status">
						<UploadSuggestionsStatus --suggestions-status-font-size="14px" />
					</div>
				{/if}
			</section>
			<div class="actions">
				{#if upload.newPatternCount > 0}
					<Button wide href={resolve('/to-review')} onclick={dismissAfterFollowing}>
						{t('upload.ready.review')}
					</Button>
					<Button type="secondary" wide onclick={later}>{t('upload.ready.later')}</Button>
					<p class="caption">{t('upload.phone.laterNoteSeveral')}</p>
				{:else}
					<Button type="secondary" wide onclick={() => upload.dismiss()}>
						{t('upload.close')}
					</Button>
				{/if}
			</div>
		{:else}
			{#if single}
				<UploadFailedBanner
					item={single}
					onclose={() => upload.dismiss()}
					--upload-panel-width="100%"
				/>
			{/if}
			<section class="choose" aria-labelledby="choose-title">
				<span class="choose-icon" aria-hidden="true">
					<FileArchive size={28} />
				</span>
				<h1 class="choose-title" id="choose-title">{t('upload.phone.title')}</h1>
				<p class="choose-text">{t('upload.phone.text')}</p>
				<Button wide onclick={() => fileInput?.click()}>{t('upload.dropzone.choose')}</Button>
				{@render zipPicker()}
				<p class="caption">{t('upload.phone.hint')}</p>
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

	.add-more {
		position: sticky;
		top: 60px;
		z-index: 5;
		margin: -8px -16px;
		padding: 8px 16px;
		background: var(--bg);
	}

	.queue {
		display: flex;
		flex-direction: column;
		gap: 14px;
		padding: 20px;
		border: 1px solid var(--border);
		border-radius: var(--radius-lg);
		background: var(--surface);
	}

	.queue.problems {
		align-self: stretch;
		padding: 12px 20px;
	}

	.queue-summary {
		margin: 0;
		color: var(--text);
		font: 600 14px/1.4 var(--font-body);
	}

	.queue-note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.result-text {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 12px;
		padding-top: 8px;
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

	.previews {
		display: flex;
		gap: 8px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.preview {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 72px;
		height: 72px;
		padding: 8px;
		border: 1px solid var(--border);
		border-radius: 10px;
		background: var(--surface);
	}

	.preview img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.preview.more {
		border-color: transparent;
		background: var(--surface-sunken);
		color: var(--text-muted);
		font: 600 15px/1.3 var(--font-body);
	}

	.actions {
		display: flex;
		flex-direction: column;
		gap: 10px;
		margin-top: auto;
	}

	.actions.pinned {
		position: sticky;
		bottom: calc(84px + env(safe-area-inset-bottom));
		margin: auto -16px -16px;
		padding: 0 16px 16px;
		background: var(--bg);
	}

	.actions.divided {
		padding-top: 12px;
		border-top: 1px solid var(--border);
	}

	.suggestions-status {
		align-self: stretch;
	}
</style>
