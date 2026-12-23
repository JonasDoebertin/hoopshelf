<script lang="ts">
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		count: number;
		onshowall: () => void;
	};

	let { count, onshowall }: Props = $props();
</script>

<div class="gallery-more-tile">
	<span class="box" aria-hidden="true">
		<span class="count">{t('galleryMoreTile.count', { count })}</span>
		<span class="label">{t('galleryMoreTile.previews', { count })}</span>
	</span>
	<button
		type="button"
		class="show-all touch-target"
		aria-label={t('galleryMoreTile.showAllLabel', { count })}
		onclick={onshowall}
	>
		{t('galleryMoreTile.showAll')}
	</button>
</div>

<style>
	.gallery-more-tile {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 6px;
		min-width: 0;
	}

	.box {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 2px;
		width: 100%;
		aspect-ratio: 4 / 3;
		border: 1px solid var(--border);
		border-radius: 10px;
		background: var(--surface-sunken);
		color: var(--text-muted);
	}

	.count {
		font: 700 22px/1.3 var(--font-heading);
	}

	.label {
		font: 400 12px/1.3 var(--font-body);
	}

	.show-all {
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--accent-ink);
		font: 600 13px/1.3 var(--font-body);
		cursor: pointer;
	}

	.show-all:hover {
		text-decoration: underline;
	}

	.show-all:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 2px;
	}
</style>
