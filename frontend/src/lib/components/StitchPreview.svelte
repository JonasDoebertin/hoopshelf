<script lang="ts">
	import Spline from '@lucide/svelte/icons/spline';
	import { THUMB_MAX_PX } from './image-size.js';

	type Props = {
		src: string | null;
		alt?: string;
		size?: number;
		variant?: 'framed' | 'sunken';
	};

	let { src, alt = '', size = 160, variant = 'framed' }: Props = $props();
</script>

<span class="stitch-preview {variant}" style:--size="{size}px">
	{#if src}
		<img {src} {alt} loading="lazy" width={THUMB_MAX_PX} height={THUMB_MAX_PX} />
	{:else}
		<Spline size={Math.round(size / 4)} aria-hidden="true" />
	{/if}
</span>

<style>
	.stitch-preview {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: var(--size);
		height: var(--size);
		overflow: hidden;
		color: var(--text-muted);
	}

	.framed {
		padding: max(4px, calc(var(--size) * 0.075));
		border: 1px solid var(--border);
		border-radius: var(--radius-md);
		background: var(--surface);
	}

	.sunken {
		padding: max(4px, calc(var(--size) * 0.08));
		border-radius: 10px;
		background: var(--surface-sunken);
	}

	img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}
</style>
