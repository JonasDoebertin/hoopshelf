<script lang="ts">
	import FileText from '@lucide/svelte/icons/file-text';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { ActionMenuItem } from './action-menu.js';
	import FileControl from './FileControl.svelte';
	import { documentMeta, type InstructionOut } from './instruction-files.js';

	type Props = {
		instruction: InstructionOut;
		actions?: ActionMenuItem[];
		/** Offers the actions somewhere else, such as a bottom sheet on the phone. */
		onactions?: () => void;
	};

	let { instruction, actions, onactions }: Props = $props();

	const hasActions = $derived(actions !== undefined || onactions !== undefined);
	/** A PDF opens in the browser's viewer; other documents download. */
	const viewUrl = $derived(instruction.view_url);
	const pagePreview = $derived(instruction.page_preview);
	let brokenPreviewUrl = $state<string>();
</script>

<article class="document-preview" class:with-actions={hasActions} aria-label={instruction.name}>
	<!-- A shortcut for the pointer; the control below carries the name and the keyboard focus. -->
	<!-- eslint-disable svelte/no-navigation-without-resolve -- the API gives the URLs -->
	<a
		class="page"
		href={viewUrl ?? instruction.download_url}
		target={viewUrl ? '_blank' : undefined}
		rel={viewUrl ? 'noopener' : undefined}
		download={viewUrl ? undefined : ''}
		tabindex="-1"
		aria-hidden="true"
	>
		{#if pagePreview && pagePreview.url !== brokenPreviewUrl}
			<img
				class="sheet drawn"
				src={pagePreview.url}
				width={pagePreview.width_px}
				height={pagePreview.height_px}
				alt=""
				loading="lazy"
				onerror={() => (brokenPreviewUrl = pagePreview.url)}
			/>
		{:else}
			<span class="sheet placeholder">
				{#if instruction.heading}
					<span class="heading">{instruction.heading}</span>
				{/if}
				<span class="line" style:width="66%"></span>
				<span class="line" style:width="75%"></span>
				<span class="line" style:width="53%"></span>
				<span class="line" style:width="70%"></span>
			</span>
		{/if}
	</a>
	<!-- eslint-enable svelte/no-navigation-without-resolve -->
	<div class="meta">
		<FileText class="icon" size={20} aria-hidden="true" />
		<span class="text">
			<span class="name" title={instruction.name}>{instruction.name}</span>
			<span class="sub">{documentMeta(instruction)}</span>
			{#if hasActions && instruction.is_added}
				<span class="sub">{t('addedByYou')}</span>
			{/if}
		</span>
		<FileControl file={instruction} {actions} {onactions} />
	</div>
</article>

<style>
	.document-preview {
		display: flex;
		flex-direction: column;
		border: 1px solid var(--border);
		border-radius: 14px;
		background: var(--surface);
	}

	.document-preview:hover {
		border-color: var(--border-strong);
	}

	.document-preview:hover .sheet {
		box-shadow: var(--shadow-md);
	}

	.document-preview:not(.with-actions):hover .meta :global(.icon-button) {
		background: var(--surface-sunken);
	}

	.page {
		display: flex;
		justify-content: center;
		height: var(--document-page-height, 200px);
		padding: 20px 36px 0;
		overflow: hidden;
		border-radius: 13px 13px 0 0;
		background: var(--surface-sunken);
		text-decoration: none;
	}

	.sheet {
		width: 100%;
		max-width: 228px;
		background: var(--surface);
		box-shadow: var(--shadow-sm);
	}

	.drawn {
		align-self: flex-start;
		height: auto;
	}

	.placeholder {
		display: flex;
		flex-direction: column;
		gap: 7px;
		padding: 14px;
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

	.meta > :global(.icon) {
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

	@media (prefers-reduced-motion: no-preference) {
		.document-preview {
			transition: border-color 120ms ease;
		}

		.sheet {
			transition: box-shadow 120ms ease;
		}
	}
</style>
