<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import type { components } from '#lib/api/schema.js';
	import { formatBytes } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import ActionMenu from './ActionMenu.svelte';
	import { FILE_MENU_WIDTH, type ActionMenuItem } from './action-menu.js';
	import { announceCompanionArchive, type CompanionPosition } from './companion-files.js';
	import FormatPill from './FormatPill.svelte';
	import IconButton from './IconButton.svelte';

	type Props = {
		file: components['schemas']['FileOut'];
		actions?: ActionMenuItem[];
		/** Offers the actions somewhere else, such as a bottom sheet on the phone. */
		onactions?: () => void;
		flagged?: boolean;
		showSize?: boolean;
		/** Set for a companion that stands below its EXP. */
		companion?: CompanionPosition;
	};

	let { file, actions, onactions, flagged = false, showSize = true, companion }: Props = $props();
</script>

<div class="file-row" class:flagged>
	{#if file.kind === 'embroidery' && file.format}
		<span class="format">
			<FormatPill format={file.format} preferred={file.is_preferred} />
		</span>
	{:else if companion}
		<span class="connector {companion}" aria-hidden="true"></span>
	{/if}
	<span class="name" class:muted={companion} title={file.name}>{file.name}</span>
	{#if showSize}
		<span class="size">{formatBytes(file.size_bytes)}</span>
	{/if}
	{#if onactions}
		<IconButton
			icon={Ellipsis}
			label={t('fileRow.actions', { file: file.name })}
			variant="plain"
			aria-haspopup="dialog"
			onclick={onactions}
		/>
	{:else if actions}
		<ActionMenu
			items={actions}
			label={t('fileRow.actions', { file: file.name })}
			width={FILE_MENU_WIDTH}
		/>
	{:else}
		<IconButton
			icon={Download}
			label={t('fileRow.download', { file: file.name })}
			variant="plain"
			href={file.download_url}
			download
			onclick={() => announceCompanionArchive(file)}
		/>
	{/if}
</div>

<style>
	.file-row {
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 44px;
		border-radius: 10px;
	}

	.flagged {
		background: var(--warning-soft);
	}

	.format {
		display: inline-flex;
		flex-shrink: 0;
		width: 64px;
	}

	.format > :global(.format-pill) {
		justify-content: center;
		width: 100%;
	}

	/* The line starts in the row above, just below the pill of the EXP or at the companion there. */
	.connector {
		position: relative;
		flex-shrink: 0;
		align-self: stretch;
		width: 64px;
	}

	.connector::before,
	.connector::after {
		position: absolute;
		left: 31px;
		background: var(--border-input);
		content: '';
	}

	.connector::before {
		top: -6px;
		bottom: 0;
		width: 1.5px;
	}

	.connector.last::before {
		bottom: 50%;
	}

	.connector::after {
		top: calc(50% - 0.75px);
		width: 27px;
		height: 1.5px;
	}

	.name {
		flex: 1;
		min-width: 0;
		overflow: hidden;
		color: var(--text);
		font: 400 13px/1.3 var(--font-mono);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.name.muted {
		color: var(--text-muted);
	}

	.size {
		flex-shrink: 0;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}
</style>
