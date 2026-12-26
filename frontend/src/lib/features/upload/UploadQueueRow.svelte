<script lang="ts">
	import ArrowRight from '@lucide/svelte/icons/arrow-right';
	import Check from '@lucide/svelte/icons/check';
	import CopyCheck from '@lucide/svelte/icons/copy-check';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
	import type { UploadItem } from '#lib/stores/upload-item.svelte.js';
	import { queueRow } from './queue.js';

	type Props = {
		item: UploadItem;
	};

	let { item }: Props = $props();

	const row = $derived(queueRow(item));
</script>

{#snippet content()}
	<span class="marker" aria-hidden="true">
		{#if row.state === 'ready'}
			<Check size={14} strokeWidth={3} />
		{:else if row.state === 'duplicate'}
			<CopyCheck size={14} />
		{:else if row.state === 'failed' || row.state === 'warning'}
			<TriangleAlert size={14} />
		{:else if row.state === 'active'}
			<span class="pulse"></span>
		{/if}
	</span>
	<span class="text">
		<span class="name">{row.name}</span>
		<span class="detail">{row.detail}</span>
	</span>
{/snippet}

{#if row.href}
	<!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- the app has no base path -->
	<a class="row {row.state}" href={row.href}>
		{@render content()}
		<span class="arrow" aria-hidden="true"><ArrowRight size={20} /></span>
	</a>
{:else}
	<div class="row {row.state}">
		{@render content()}
	</div>
{/if}

<style>
	.row {
		display: flex;
		gap: 12px;
		padding: 8px 0;
		border-radius: 10px;
		color: inherit;
		text-align: start;
		text-decoration: none;
	}

	a.row:hover .name {
		text-decoration: underline;
	}

	a.row:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}

	.marker {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 24px;
		height: 24px;
		border-radius: var(--radius-pill);
	}

	.pending .marker {
		border: 1.5px solid var(--border-strong);
		background: var(--surface);
	}

	.active .marker {
		border: 2.5px solid var(--accent);
		background: var(--surface);
	}

	.ready .marker {
		background: var(--accent);
		color: var(--text-inverse);
	}

	.duplicate .marker {
		background: var(--info-soft);
		color: var(--info);
	}

	.failed .marker {
		background: var(--danger-soft);
		color: var(--danger);
	}

	.warning .marker {
		background: var(--warning-soft);
		color: var(--warning);
	}

	.pulse {
		width: 10px;
		height: 10px;
		border-radius: var(--radius-pill);
		background: var(--accent);
	}

	@media (prefers-reduced-motion: no-preference) {
		.pulse {
			animation: pulse 1200ms ease-in-out infinite alternate;
		}
	}

	@keyframes pulse {
		from {
			opacity: 1;
		}

		to {
			opacity: 0.35;
		}
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
		padding-top: 3px;
	}

	.name {
		overflow: hidden;
		color: var(--text);
		font: 600 14px/1.3 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.detail {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.arrow {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		color: var(--accent);
	}
</style>
