<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import type { components } from '#lib/api/schema.js';
	import { formatBytes } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import ActionMenu from './ActionMenu.svelte';
	import type { ActionMenuItem } from './action-menu.js';
	import FormatPill from './FormatPill.svelte';
	import IconButton from './IconButton.svelte';

	type Props = {
		file: components['schemas']['FileOut'];
		actions?: ActionMenuItem[];
	};

	let { file, actions }: Props = $props();
</script>

<div class="file-row">
	{#if file.kind === 'embroidery' && file.format}
		<span class="format">
			<FormatPill format={file.format} preferred={file.is_preferred} />
		</span>
	{/if}
	<span class="name" title={file.name}>{file.name}</span>
	<span class="size">{formatBytes(file.size_bytes)}</span>
	{#if actions}
		<ActionMenu items={actions} label={t('fileRow.actions', { file: file.name })} />
	{:else}
		<IconButton
			icon={Download}
			label={t('fileRow.download', { file: file.name })}
			variant="plain"
			href={file.download_url}
			download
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

	.format {
		display: inline-flex;
		flex-shrink: 0;
		width: 64px;
	}

	.format > :global(.format-pill) {
		justify-content: center;
		width: 100%;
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

	.size {
		flex-shrink: 0;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}
</style>
