<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import type { components } from '#lib/api/schema.js';
	import ActionMenu from '#lib/components/ActionMenu.svelte';
	import Badge from '#lib/components/Badge.svelte';
	import Button from '#lib/components/Button.svelte';
	import { formatBytes } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import { formatDownloadHref } from '#lib/api/downloads.js';
	import { downloadFileName } from './download-name.js';

	type DownloadOut = components['schemas']['DownloadOut'];

	type Props = {
		patternId: number;
		title: string;
		preferredFormat: string;
		/** At least one entry. */
		downloads: DownloadOut[];
	};

	let { patternId, title, preferredFormat, downloads }: Props = $props();

	const preferred = $derived(downloads.find((entry) => entry.is_preferred));
	const primary = $derived(preferred ?? downloads[0]);
	const others = $derived(downloads.filter((entry) => entry !== primary));

	const files = (entry: DownloadOut) => t('editor.fileCount', { count: entry.file_count });

	/** The browser downloads the archive by itself; the toast names what arrives. */
	function announce(entry: DownloadOut) {
		toasts.show(
			t('detail.downloadToast', {
				name: downloadFileName(title, entry.format),
				files: files(entry)
			})
		);
	}
</script>

<section class="download-actions">
	<div class="row">
		<span class="all">
			<Button
				icon={Download}
				wide
				href={formatDownloadHref(patternId, primary.format)}
				download
				onclick={() => announce(primary)}
			>
				{t('detail.downloadAll', { format: primary.format })}
			</Button>
		</span>
		{#if others.length > 0}
			<span class="other">
				<ActionMenu
					label={t('detail.otherFormat')}
					items={others.map((entry) => ({
						label: t('detail.otherFormatItem', {
							format: entry.format,
							files: files(entry),
							size: formatBytes(entry.total_bytes)
						}),
						href: formatDownloadHref(patternId, entry.format),
						onselect: () => announce(entry)
					}))}
				>
					{#snippet trigger({ props })}
						<button {...props} type="button" class="other-format">
							{t('detail.otherFormat')}
						</button>
					{/snippet}
				</ActionMenu>
			</span>
		{/if}
	</div>
	<p class="detail">
		{#if !preferred}
			<Badge>{t('patternCard.noPreferred', { format: preferredFormat })}</Badge>
		{/if}
		{t('detail.downloadDetail', { files: files(primary), size: formatBytes(primary.total_bytes) })}
	</p>
</section>

<style>
	.download-actions {
		display: flex;
		flex-direction: column;
		gap: 12px;
		padding: 20px;
		border: 1px solid var(--border);
		border-radius: 20px;
		background: var(--surface);
		box-shadow: var(--shadow-sm);
	}

	.row {
		display: flex;
		gap: 10px;
	}

	.all {
		display: flex;
		flex: 1;
		min-width: 0;
	}

	.all :global(.button) {
		height: 56px;
		font-size: 17px;
	}

	.other-format {
		height: 56px;
		padding: 0 18px;
		border: 1px solid var(--border-strong);
		border-radius: 10px;
		background: var(--surface);
		color: var(--text);
		font: 600 15px/1.2 var(--font-body);
		white-space: nowrap;
		cursor: pointer;
		transition: background-color 120ms ease;
	}

	.other-format:hover,
	.other-format[aria-expanded='true'] {
		background: var(--surface-sunken);
	}

	.other-format:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	@media (max-width: 639px) {
		.row {
			flex-direction: column;
		}
	}

	.detail {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px;
		margin: 0;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}
</style>
