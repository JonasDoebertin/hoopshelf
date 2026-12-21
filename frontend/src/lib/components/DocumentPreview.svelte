<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import ExternalLink from '@lucide/svelte/icons/external-link';
	import FileText from '@lucide/svelte/icons/file-text';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import IconButton from './IconButton.svelte';

	type Props = {
		instruction: components['schemas']['InstructionOut'];
	};

	let { instruction }: Props = $props();

	const type = $derived(instruction.document_type.toUpperCase());
	const meta = $derived(
		instruction.page_count === null
			? type
			: t('documentPreview.meta', {
					type,
					pages: t('documentPreview.pages', { count: instruction.page_count })
				})
	);
	/** A PDF opens in the browser's viewer; other documents download. */
	const viewUrl = $derived(instruction.view_url);
</script>

<article class="document-preview" aria-label={instruction.name}>
	<div class="page" aria-hidden="true">
		<div class="sheet">
			{#if instruction.heading}
				<span class="heading">{instruction.heading}</span>
			{/if}
			<span class="line" style:width="66%"></span>
			<span class="line" style:width="75%"></span>
			<span class="line" style:width="53%"></span>
			<span class="line" style:width="70%"></span>
		</div>
	</div>
	<div class="meta">
		<FileText class="icon" size={20} aria-hidden="true" />
		<span class="text">
			<span class="name" title={instruction.name}>{instruction.name}</span>
			<span class="sub">{meta}</span>
		</span>
		{#if viewUrl}
			<IconButton
				icon={ExternalLink}
				label={t('documentPreview.open', { file: instruction.name })}
				variant="plain"
				href={viewUrl}
				target="_blank"
				rel="noopener"
			/>
		{:else}
			<IconButton
				icon={Download}
				label={t('fileRow.download', { file: instruction.name })}
				variant="plain"
				href={instruction.download_url}
				download
			/>
		{/if}
	</div>
</article>

<style>
	.document-preview {
		display: flex;
		flex-direction: column;
		overflow: hidden;
		border: 1px solid var(--border);
		border-radius: 14px;
		background: var(--surface);
	}

	.page {
		display: flex;
		justify-content: center;
		height: 200px;
		padding: 20px 36px 0;
		overflow: hidden;
		background: var(--surface-sunken);
	}

	.sheet {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 7px;
		max-width: 228px;
		padding: 14px;
		background: var(--surface);
		box-shadow: var(--shadow-sm);
	}

	.heading {
		margin-bottom: 8px;
		overflow: hidden;
		color: var(--text);
		font: 700 10px/1.3 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.line {
		height: 4px;
		border-radius: 2px;
		background: var(--border);
	}

	.meta {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 12px 8px 12px 14px;
	}

	.meta :global(.icon) {
		flex-shrink: 0;
		color: var(--danger);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		min-width: 0;
	}

	.name {
		overflow: hidden;
		color: var(--text);
		font: 600 14px/1.3 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.sub {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}
</style>
