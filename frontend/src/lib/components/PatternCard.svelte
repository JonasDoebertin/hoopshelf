<script lang="ts">
	import Image from '@lucide/svelte/icons/image';
	import { resolve } from '$app/paths';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import Badge from './Badge.svelte';
	import Checkbox from './Checkbox.svelte';
	import FormatPill from './FormatPill.svelte';
	import { THUMB_MAX_PX } from './image-size.js';

	type Props = {
		pattern: components['schemas']['PatternSummary'];
		/** Picks the pattern instead of opening it, while patterns are being selected. */
		onselect?: () => void;
		selected?: boolean;
	};

	let { pattern, onselect, selected = false }: Props = $props();

	const designs = $derived(t('pattern.designs', { count: pattern.design_count }));
	const meta = $derived(
		pattern.category ? t('pattern.meta', { category: pattern.category.name, designs }) : designs
	);
	const otherFormats = $derived(
		pattern.formats.filter((format) => format !== pattern.preferred_format).join(', ')
	);
	const href = $derived(
		pattern.status === 'to_review'
			? resolve('/patterns/[id]/review', { id: String(pattern.id) })
			: resolve('/patterns/[id]', { id: String(pattern.id) })
	);
</script>

{#snippet content()}
	<span class="cover" class:stitch={pattern.cover?.kind === 'stitch'}>
		{#if pattern.cover}
			<img
				src={pattern.cover.thumb_url}
				alt=""
				loading="lazy"
				width={THUMB_MAX_PX}
				height={THUMB_MAX_PX}
			/>
		{:else}
			<span class="placeholder" data-placeholder>
				<Image size={32} aria-hidden="true" />
			</span>
		{/if}
		{#if pattern.status === 'to_review'}
			<span class="review-badge">
				<Badge tone="review">{t('pattern.toReview')}</Badge>
			</span>
		{/if}
		{#if onselect}
			<span class="mark"><Checkbox checked={selected} size={28} /></span>
		{/if}
	</span>
	<span class="body">
		<span class="title">{pattern.title}</span>
		<span class="meta">{meta}</span>
		<span class="formats">
			{#if pattern.has_preferred_format}
				<FormatPill format={pattern.preferred_format} preferred />
				{#if otherFormats}
					<span class="other-formats">
						{t('patternCard.otherFormats', { formats: otherFormats })}
					</span>
				{/if}
			{:else}
				<Badge>{t('patternCard.noPreferred', { format: pattern.preferred_format })}</Badge>
				{#if otherFormats}
					<span class="other-formats">{otherFormats}</span>
				{/if}
			{/if}
		</span>
	</span>
{/snippet}

{#if onselect}
	<button
		type="button"
		class="pattern-card selectable"
		class:selected
		role="checkbox"
		aria-checked={selected}
		onclick={onselect}
	>
		{@render content()}
	</button>
{:else}
	<a class="pattern-card" {href}>{@render content()}</a>
{/if}

<style>
	.pattern-card {
		container-type: inline-size;
		display: flex;
		flex-direction: column;
		overflow: hidden;
		border: 1px solid var(--border);
		border-radius: var(--radius-lg);
		background: var(--surface);
		color: inherit;
		text-decoration: none;
	}

	.pattern-card:hover {
		border-color: var(--border-strong);
		box-shadow: var(--shadow-sm);
	}

	.selectable {
		width: 100%;
		padding: 0;
		font: inherit;
		text-align: left;
		cursor: pointer;
	}

	.selected,
	.selected:hover {
		border-color: var(--accent);
		box-shadow: 0 0 0 1px var(--accent);
	}

	.pattern-card:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.cover {
		position: relative;
		display: flex;
		height: 204px;
		background: var(--surface-sunken);
	}

	.cover.stitch {
		padding: 16px;
	}

	.cover img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.placeholder {
		display: flex;
		flex: 1;
		align-items: center;
		justify-content: center;
		color: var(--border-strong);
	}

	.review-badge {
		position: absolute;
		top: 12px;
		left: 12px;
	}

	.mark {
		position: absolute;
		top: 12px;
		right: 12px;
		display: flex;
	}

	.body {
		display: flex;
		flex-direction: column;
		gap: 6px;
		padding: 14px 16px 16px;
	}

	.title {
		overflow: hidden;
		color: var(--text);
		font: 700 18px/1.3 var(--font-heading);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.meta {
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.formats {
		display: flex;
		align-items: center;
		gap: 6px;
		min-width: 0;
		padding-top: 6px;
	}

	.other-formats {
		overflow: hidden;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	@container (max-width: 280px) {
		.cover {
			height: 180px;
		}
	}

	@container (max-width: 220px) {
		.cover {
			height: 132px;
		}

		.body {
			gap: 3px;
			padding: 10px 12px 12px;
		}

		.title {
			font-size: 15px;
		}

		.meta {
			font-size: 13px;
		}

		.other-formats {
			display: none;
		}
	}

	@media (prefers-reduced-motion: no-preference) {
		.pattern-card {
			transition:
				border-color 120ms ease,
				box-shadow 120ms ease;
		}
	}
</style>
