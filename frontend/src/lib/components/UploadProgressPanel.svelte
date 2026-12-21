<script lang="ts">
	import FileArchive from '@lucide/svelte/icons/file-archive';
	import Minus from '@lucide/svelte/icons/minus';
	import Plus from '@lucide/svelte/icons/plus';
	import type { components } from '#lib/api/schema.js';
	import { formatBytes } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import IconButton from './IconButton.svelte';
	import ProgressStep from './ProgressStep.svelte';
	import {
		overallFraction,
		transferText,
		uploadStepRows,
		type UploadStepRow
	} from './upload-steps.js';

	type Props = {
		filename: string;
		job: components['schemas']['JobOut'] | null;
		sentBytes: number;
		totalBytes: number;
		secondsLeft: number | null;
		steps?: UploadStepRow[];
		summary?: string;
		note?: string;
		collapsible?: boolean;
	};

	let {
		filename,
		job,
		sentBytes,
		totalBytes,
		secondsLeft,
		steps,
		summary,
		note,
		collapsible = true
	}: Props = $props();

	const id = $props.id();
	let collapsed = $state(false);

	const transfer = $derived({ sentBytes, totalBytes, secondsLeft });
	const rows = $derived(steps ?? uploadStepRows(job, transfer));
	const percent = $derived(Math.round(overallFraction(rows) * 100));
	const summaryText = $derived(
		summary ?? (job ? formatBytes(job.size_bytes ?? totalBytes) : transferText(transfer))
	);
</script>

<section class="panel" role="status" aria-live="polite" aria-labelledby="{id}-name">
	<div class="head">
		<span class="icon" aria-hidden="true">
			<FileArchive size={20} />
		</span>
		<span class="title">
			<span class="name" id="{id}-name">{filename}</span>
			<span class="summary">{summaryText}</span>
		</span>
		{#if collapsible}
			<IconButton
				icon={collapsed ? Plus : Minus}
				label={collapsed ? t('upload.progress.showSteps') : t('upload.progress.hideSteps')}
				variant="plain"
				size={36}
				aria-expanded={!collapsed}
				aria-controls="{id}-steps"
				onclick={() => (collapsed = !collapsed)}
			/>
		{/if}
	</div>
	<div
		class="bar"
		role="progressbar"
		aria-labelledby="{id}-name"
		aria-valuemin={0}
		aria-valuemax={100}
		aria-valuenow={percent}
	>
		<span class="fill" style:width="{percent}%"></span>
	</div>
	<div id="{id}-steps" class="steps" hidden={collapsed}>
		{#if !collapsed}
			<ol>
				{#each rows as row, index (row.key)}
					<ProgressStep
						state={row.state}
						label={row.label}
						detail={row.detail}
						last={index === rows.length - 1}
					/>
				{/each}
			</ol>
			<p class="note">{note ?? t('upload.progress.note')}</p>
		{/if}
	</div>
</section>

<style>
	.panel {
		display: flex;
		flex-direction: column;
		gap: 14px;
		width: var(--upload-panel-width, 360px);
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

	.title {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.name {
		overflow: hidden;
		color: var(--text);
		font: 600 14px/1.4 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.summary {
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.bar {
		height: 6px;
		overflow: hidden;
		border-radius: var(--radius-pill);
		background: var(--surface-sunken);
	}

	.fill {
		display: block;
		height: 100%;
		border-radius: var(--radius-pill);
		background: var(--accent);
		transition: width 200ms ease;
	}

	@media (prefers-reduced-motion: reduce) {
		.fill {
			transition: none;
		}
	}

	.steps {
		display: flex;
		flex-direction: column;
		gap: 14px;
	}

	.steps[hidden] {
		display: none;
	}

	ol {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.note {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}
</style>
