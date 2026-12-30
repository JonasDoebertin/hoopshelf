<script lang="ts">
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Image from '@lucide/svelte/icons/image';
	import { resolve } from '$app/paths';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import Badge from './Badge.svelte';
	import Checkbox from './Checkbox.svelte';
	import FittingTags from './FittingTags.svelte';
	import { THUMB_MAX_PX } from './image-size.js';

	type Props = {
		pattern: components['schemas']['PatternSummary'];
		/** Picks the pattern instead of opening it, while patterns are being selected. */
		onselect?: () => void;
		selected?: boolean;
	};

	const SEPARATOR = ' · ';

	let { pattern, onselect, selected = false }: Props = $props();

	const match = $derived(
		pattern.match ? t(`match.${pattern.match.field}`, { text: pattern.match.text }) : null
	);
	const designs = $derived(t('pattern.designs', { count: pattern.design_count }));
	const otherFormats = $derived(pattern.has_preferred_format ? '' : pattern.formats.join(', '));
	const href = $derived(
		pattern.status === 'to_review'
			? resolve('/patterns/[id]/review', { id: String(pattern.id) })
			: resolve('/patterns/[id]', { id: String(pattern.id) })
	);
</script>

{#snippet content()}
	{#if onselect}
		<span class="mark"><Checkbox checked={selected} /></span>
	{/if}
	<span class="layout">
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
		<span class="title" class:alone={match && !pattern.category && !otherFormats}>
			{pattern.title}
		</span>
		<span class="meta" class:with-match={match}>
			{#if pattern.category}
				<span class="category">{pattern.category.name}</span><span class="separator">
					{SEPARATOR}
				</span>
			{/if}
			<span class="detail">{match ?? designs}</span>
		</span>
		<span class="tags"><FittingTags tags={pattern.tags} /></span>
		<span class="format">
			{#if pattern.has_preferred_format}
				<span class="pill"><Badge tone="accent">{pattern.preferred_format}</Badge></span>
			{:else}
				<span class="pill">
					<Badge tone="no-format">
						{t('patternCard.noPreferred', { format: pattern.preferred_format })}
					</Badge>
				</span>
				{#if otherFormats}
					<span class="other-formats">{otherFormats}</span>
				{/if}
			{/if}
		</span>
		{#if !onselect}
			<span class="chevron">
				<ChevronRight size={20} aria-hidden="true" />
			</span>
		{/if}
	</span>
{/snippet}

{#if onselect}
	<button
		type="button"
		class="pattern-row selectable"
		class:selected
		role="checkbox"
		aria-checked={selected}
		onclick={onselect}
	>
		{@render content()}
	</button>
{:else}
	<a class="pattern-row" {href}>{@render content()}</a>
{/if}

<style>
	.pattern-row {
		container-type: inline-size;
		display: flex;
		align-items: center;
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

	.selectable {
		gap: 12px;
		width: 100%;
		padding-left: 15px;
		font: inherit;
		text-align: left;
		cursor: pointer;
	}

	.selected,
	.selected:hover {
		border-color: var(--accent);
		box-shadow: 0 0 0 1px var(--accent);
	}

	.mark {
		display: flex;
	}

	.pattern-row:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.layout {
		display: grid;
		flex: 1;
		grid-template:
			'thumb title tags format chevron' auto
			'thumb meta tags format chevron' auto
			/ auto minmax(0, 45fr) minmax(0, 55fr) 128px auto;
		align-items: center;
		gap: 2px 16px;
		min-width: 0;
	}

	.thumb {
		display: flex;
		grid-area: thumb;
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

	.title,
	.meta,
	.category {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.title {
		grid-area: title;
		align-self: end;
		color: var(--text);
		font: 700 16px/1.3 var(--font-body);
	}

	.meta {
		grid-area: meta;
		align-self: start;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.meta.with-match {
		display: -webkit-box;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
		white-space: normal;
	}

	.tags {
		grid-area: tags;
		min-width: 0;
		padding-left: 8px;
	}

	.format {
		display: flex;
		grid-area: format;
		flex-direction: column;
		align-items: flex-start;
		gap: 4px;
	}

	.pill {
		display: flex;
	}

	.other-formats {
		max-width: 100%;
		overflow: hidden;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.chevron {
		display: flex;
		grid-area: chevron;
		color: var(--text-muted);
	}

	/* The container is the row without its padding: a row of 880 px still shows its tags. */
	@container (max-width: 851px) {
		.layout {
			grid-template:
				'thumb title format chevron' auto
				'thumb meta format chevron' auto
				/ auto minmax(0, 1fr) 128px auto;
		}

		.tags {
			display: none;
		}
	}

	/* The pill shares the first line and the other formats the second, each only as wide as it needs. */
	@container (max-width: 640px) {
		.layout {
			grid-template:
				'thumb title title pill' auto
				'thumb meta others others' auto
				'match match match match' auto
				/ auto minmax(0, 1fr) auto auto;
			column-gap: 0;
		}

		.thumb {
			margin-right: 16px;
		}

		.format {
			display: contents;
		}

		.pill {
			grid-area: pill;
			align-self: end;
			margin-left: 8px;
		}

		.other-formats {
			grid-area: others;
			align-self: start;
			max-width: 84px;
			margin-left: 8px;
			text-align: right;
		}

		.chevron,
		.with-match .separator {
			display: none;
		}

		.title.alone {
			grid-row: 1 / span 2;
			align-self: center;
		}

		.meta.with-match {
			display: contents;
		}

		.with-match .category {
			grid-area: meta;
			align-self: start;
			white-space: nowrap;
		}

		.with-match .detail {
			display: -webkit-box;
			grid-area: match;
			margin-top: 6px;
			overflow: hidden;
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
