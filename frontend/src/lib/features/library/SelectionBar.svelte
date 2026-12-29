<script lang="ts">
	import type { Attachment } from 'svelte/attachments';
	import Button from '#lib/components/Button.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		count: number;
		/** Picked patterns that the list does not show, as after a search. */
		hiddenCount: number;
		canMerge: boolean;
		oncancel: () => void;
		onmerge: () => void;
	};

	let { count, hiddenCount, canMerge, oncancel, onmerge }: Props = $props();

	/** What floats at the bottom of the window, such as a toast, moves up above the bar. */
	const reserveSpace: Attachment<HTMLElement> = (bar) => {
		const root = document.documentElement;
		const observer = new ResizeObserver(() =>
			root.style.setProperty('--bottom-bar-height', `${bar.offsetHeight}px`)
		);
		observer.observe(bar);
		return () => {
			observer.disconnect();
			root.style.removeProperty('--bottom-bar-height');
		};
	};
</script>

<section class="selection-bar" aria-label={t('selection.pick')} {@attach reserveSpace}>
	<p class="text" class:empty={count === 0} role="status">
		{count === 0 ? t('selection.pick') : t('selection.count', { count })}
		{#if hiddenCount > 0}
			<span class="hidden-count">{t('selection.notShown', { count: hiddenCount })}</span>
		{/if}
	</p>
	<div class="actions">
		<Button type="secondary" onclick={oncancel}>{t('common.cancel')}</Button>
		<Button disabled={!canMerge} onclick={onmerge}>{t('selection.merge')}</Button>
	</div>
</section>

<style>
	.selection-bar {
		position: fixed;
		right: 0;
		bottom: 0;
		left: 0;
		z-index: 30;
		display: flex;
		align-items: center;
		gap: 24px;
		padding: 14px 32px calc(14px + env(safe-area-inset-bottom));
		border-top: 1px solid var(--border);
		background: var(--surface);
	}

	.text {
		flex: 1;
		margin: 0;
		color: var(--text);
		font: 700 16px/1.3 var(--font-body);
	}

	.text.empty {
		font-weight: 500;
	}

	.hidden-count {
		color: var(--text-muted);
		font-weight: 400;
	}

	.actions {
		display: flex;
		gap: 10px;
	}

	@media (max-width: 639px) {
		.selection-bar {
			flex-direction: column;
			align-items: stretch;
			gap: 10px;
			padding: 12px 16px calc(12px + env(safe-area-inset-bottom));
		}

		.actions > :global(*) {
			flex: 1 1 0;
		}
	}

	@media (min-width: 1200px) {
		.selection-bar {
			padding-right: 64px;
			padding-left: 64px;
		}
	}
</style>
