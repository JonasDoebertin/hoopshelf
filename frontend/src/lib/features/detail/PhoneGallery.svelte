<script lang="ts">
	import ImageIcon from '@lucide/svelte/icons/image';
	import type { components } from '#lib/api/schema.js';
	import { FULL_MAX_PX } from '#lib/components/image-size.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { galleryOrder, imageLabel } from './gallery.js';

	type ImageOut = components['schemas']['ImageOut'];
	type DesignOut = components['schemas']['DesignOut'];

	type Props = {
		images: ImageOut[];
		designs: DesignOut[];
		/** The pattern title, for the photos. */
		title: string;
	};

	let { images, designs, title }: Props = $props();

	const ordered = $derived(galleryOrder(images));
	let scroller = $state<HTMLElement>();
	let index = $state(0);
	/** The slide a key sent the scroller to, while a smooth scroll is still on its way there. */
	let destination: number | null = null;

	/** Scroll snapping leaves the scroller on a whole slide, so its position names the slide. */
	function followScroll() {
		if (!scroller || scroller.clientWidth === 0) return;
		const slide = Math.round(scroller.scrollLeft / scroller.clientWidth);
		index = Math.min(Math.max(slide, 0), ordered.length - 1);
		if (index === destination) destination = null;
	}

	function showSlide(next: number) {
		if (!scroller) return;
		const target = Math.min(Math.max(next, 0), ordered.length - 1);
		const left = target * scroller.clientWidth;
		destination = scroller.scrollLeft === left ? null : target;
		scroller.scrollTo({ left });
	}

	function stepWithKeys(event: KeyboardEvent) {
		const from = destination ?? index;
		const steps: Record<string, number> = {
			ArrowLeft: from - 1,
			ArrowRight: from + 1,
			Home: 0,
			End: ordered.length - 1
		};
		if (!(event.key in steps)) return;
		event.preventDefault();
		showSlide(steps[event.key]);
	}
</script>

<section class="phone-gallery" aria-label={t('detail.gallery.label')}>
	{#if ordered.length === 0}
		<div class="slide empty"><ImageIcon size={40} aria-hidden="true" /></div>
	{:else}
		<!-- A scrollable list takes focus and the arrow keys. -->
		<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
		<ul
			class="slides"
			bind:this={scroller}
			tabindex={ordered.length > 1 ? 0 : undefined}
			aria-label={t('detail.gallery.label')}
			onscroll={followScroll}
			onscrollend={() => (destination = null)}
			onkeydown={stepWithKeys}
		>
			{#each ordered as image, position (image.id)}
				<li class="slide {image.kind}" aria-current={position === index ? 'true' : undefined}>
					<img
						src={image.full_url}
						alt={imageLabel(image, designs, title)}
						loading={position === 0 ? 'eager' : 'lazy'}
						width={FULL_MAX_PX}
						height={FULL_MAX_PX}
					/>
				</li>
			{/each}
		</ul>
		{#if ordered.length > 1}
			<span class="counter">
				{t('detail.gallery.counter', { current: index + 1, total: ordered.length })}
			</span>
		{/if}
	{/if}
</section>

<style>
	.phone-gallery {
		position: relative;
		height: 230px;
		overflow: hidden;
		border-radius: 16px;
		background: var(--surface-sunken);
	}

	.slides {
		display: flex;
		height: 100%;
		margin: 0;
		padding: 0;
		overflow-x: auto;
		overscroll-behavior-x: contain;
		list-style: none;
		scroll-snap-type: x mandatory;
		scrollbar-width: none;
	}

	.slides::-webkit-scrollbar {
		display: none;
	}

	.slides:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
		border-radius: 16px;
	}

	.slide {
		display: flex;
		flex: 0 0 100%;
		align-items: center;
		justify-content: center;
		height: 100%;
		scroll-snap-align: start;
		scroll-snap-stop: always;
		color: var(--text-muted);
	}

	.slide.stitch {
		padding: 16px;
		background: var(--surface);
	}

	.slide img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.counter {
		position: absolute;
		right: 10px;
		bottom: 10px;
		padding: 4px 10px;
		border-radius: var(--radius-pill);
		background: color-mix(in srgb, var(--text) 80%, transparent);
		color: var(--text-inverse);
		font: 600 12px/1.3 var(--font-body);
		pointer-events: none;
	}

	@media (prefers-reduced-motion: no-preference) {
		.slides {
			scroll-behavior: smooth;
		}
	}
</style>
