<script lang="ts">
	import ArrowRight from '@lucide/svelte/icons/arrow-right';
	import Image from '@lucide/svelte/icons/image';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { THUMB_MAX_PX } from './image-size.js';

	type Props = {
		pattern: components['schemas']['PatternSummary'];
		href: string;
		onclick?: (event: MouseEvent) => void;
	};

	let { pattern, href, onclick }: Props = $props();

	const designs = $derived(t('pattern.designs', { count: pattern.design_count }));
	const meta = $derived(
		pattern.category ? t('pattern.meta', { category: pattern.category.name, designs }) : designs
	);
</script>

<!-- eslint-disable svelte/no-navigation-without-resolve -- callers pass resolved paths -->
<a class="pattern-link" {href} {onclick}>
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
			<Image size={22} aria-hidden="true" />
		{/if}
	</span>
	<span class="text">
		<span class="title">{pattern.title}</span>
		<span class="meta">{meta}</span>
	</span>
	<ArrowRight class="arrow" size={20} aria-hidden="true" />
</a>

<!-- eslint-enable svelte/no-navigation-without-resolve -->

<style>
	.pattern-link {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 10px;
		border-radius: var(--radius-md);
		background: var(--surface-sunken);
		color: inherit;
		text-decoration: none;
	}

	.pattern-link:hover {
		background: color-mix(in srgb, var(--surface-sunken) 85%, var(--border-strong));
	}

	.pattern-link:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.thumb {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 52px;
		height: 52px;
		overflow: hidden;
		border-radius: var(--radius-sm);
		background: var(--surface);
		color: var(--text-muted);
	}

	.thumb.stitch {
		padding: 4px;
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

	.title {
		overflow: hidden;
		color: var(--text);
		font: 700 15px/1.3 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.meta {
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.pattern-link :global(.arrow) {
		flex-shrink: 0;
		color: var(--accent);
	}

	@media (prefers-reduced-motion: no-preference) {
		.pattern-link {
			transition: background-color 120ms ease;
		}
	}
</style>
