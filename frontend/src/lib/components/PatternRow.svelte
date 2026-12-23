<script lang="ts">
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Image from '@lucide/svelte/icons/image';
	import { resolve } from '$app/paths';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import Badge from './Badge.svelte';
	import { THUMB_MAX_PX } from './image-size.js';

	type Props = {
		pattern: components['schemas']['PatternSummary'];
	};

	let { pattern }: Props = $props();

	const detail = $derived(
		pattern.match
			? t(`match.${pattern.match.field}`, { text: pattern.match.text })
			: t('pattern.designs', { count: pattern.design_count })
	);
	const meta = $derived(pattern.category ? `${pattern.category.name} · ${detail}` : detail);
	const href = $derived(
		pattern.status === 'to_review'
			? resolve('/patterns/[id]/review', { id: String(pattern.id) })
			: resolve('/patterns/[id]', { id: String(pattern.id) })
	);
</script>

<a class="pattern-row" {href}>
	<span class="thumb" class:stitch={pattern.cover?.kind === 'stitch'}>
		{#if pattern.cover}
			<img
				src={pattern.cover.thumb_url}
				alt=""
				loading="lazy"
				width={THUMB_MAX_PX}
				height={THUMB_MAX_PX}
			/>
		{:else}
			<Image size={24} aria-hidden="true" />
		{/if}
	</span>
	<span class="text">
		<span class="title">{pattern.title}</span>
		<span class="meta">{meta}</span>
	</span>
	<span class="tags">
		{#each pattern.tags as tag (tag)}
			<Badge>{tag}</Badge>
		{/each}
	</span>
	<span class="badges">
		{#if pattern.status === 'to_review'}
			<Badge tone="review">{t('pattern.toReview')}</Badge>
		{/if}
		{#if pattern.has_preferred_format}
			<Badge tone="accent">{pattern.preferred_format}</Badge>
		{:else}
			<Badge>{t('patternCard.noPreferred', { format: pattern.preferred_format })}</Badge>
		{/if}
	</span>
	<span class="chevron">
		<ChevronRight size={20} aria-hidden="true" />
	</span>
</a>

<style>
	.pattern-row {
		container-type: inline-size;
		display: flex;
		align-items: center;
		gap: 16px;
		min-height: 88px;
		padding: 13px 16px 13px 10px;
		border: 1px solid var(--border);
		border-radius: var(--radius-md);
		background: var(--surface);
		color: inherit;
		text-decoration: none;
	}

	.pattern-row:hover {
		border-color: var(--border-strong);
		box-shadow: var(--shadow-sm);
	}

	.pattern-row:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.thumb {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 60px;
		height: 60px;
		padding: 6px;
		border-radius: var(--radius-sm);
		background: var(--surface-sunken);
		color: var(--border-strong);
	}

	.thumb.stitch {
		padding: 5px;
	}

	.thumb img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.title,
	.meta {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.title {
		color: var(--text);
		font: 700 16px/1.3 var(--font-body);
	}

	.meta {
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.tags {
		display: flex;
		flex-shrink: 0;
		gap: 6px;
		width: 200px;
		overflow: hidden;
	}

	.badges {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		gap: 16px;
	}

	.chevron {
		display: flex;
		flex-shrink: 0;
		color: var(--text-muted);
	}

	@container (max-width: 880px) {
		.tags {
			display: none;
		}
	}

	@container (max-width: 640px) {
		.chevron {
			display: none;
		}

		.badges {
			flex-direction: column;
			align-items: flex-end;
			gap: 6px;
		}

		.meta {
			display: -webkit-box;
			-webkit-box-orient: vertical;
			-webkit-line-clamp: 2;
			line-clamp: 2;
			white-space: normal;
		}
	}

	@media (prefers-reduced-motion: no-preference) {
		.pattern-row {
			transition:
				border-color 120ms ease,
				box-shadow 120ms ease;
		}
	}
</style>
