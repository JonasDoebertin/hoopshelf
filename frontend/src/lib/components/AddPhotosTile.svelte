<script lang="ts">
	import ImagePlus from '@lucide/svelte/icons/image-plus';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		onclick: () => void;
	};

	let { onclick }: Props = $props();
</script>

<button type="button" class="add-photos-tile" {onclick}>
	<ImagePlus size={22} aria-hidden="true" />
	<span class="label">{t('editor.cover.addPhotos')}</span>
</button>

<style>
	.add-photos-tile {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 6px;
		width: 100%;
		aspect-ratio: 104 / 105;
		padding: 8px;
		border: 1px dashed var(--accent);
		border-radius: 10px;
		background: var(--accent-soft);
		color: var(--accent);
		cursor: pointer;
	}

	.add-photos-tile:active {
		background: var(--surface-sunken);
	}

	.add-photos-tile:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -1px;
	}

	.label {
		max-width: 100%;
		color: var(--accent-ink);
		font: 600 13px/1.3 var(--font-body);
		text-align: center;
	}
</style>
