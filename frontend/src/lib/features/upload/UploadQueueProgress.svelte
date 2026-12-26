<script lang="ts">
	import { t } from '#lib/i18n/index.svelte.js';
	import type { UploadItem } from '#lib/stores/upload-item.svelte.js';
	import { queueFraction } from './queue.js';

	type Props = {
		items: UploadItem[];
	};

	let { items }: Props = $props();

	const percent = $derived(Math.round(queueFraction(items) * 100));
</script>

<div
	class="bar"
	role="progressbar"
	aria-label={t('upload.queue.adding', { count: items.length })}
	aria-valuemin={0}
	aria-valuemax={100}
	aria-valuenow={percent}
>
	<span class="fill" style:width="{percent}%"></span>
</div>

<style>
	.bar {
		height: 6px;
		overflow: hidden;
		border-radius: var(--radius-pill);
		background: var(--surface-sunken);
	}

	.fill {
		display: block;
		height: 100%;
		border-radius: var(--radius-pill);
		background: var(--accent);
	}

	@media (prefers-reduced-motion: no-preference) {
		.fill {
			transition: width 200ms ease;
		}
	}
</style>
