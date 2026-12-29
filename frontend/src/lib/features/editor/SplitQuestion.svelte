<script lang="ts">
	import Info from '@lucide/svelte/icons/info';
	import Button from '#lib/components/Button.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		motifCount: number;
		keeping: boolean;
		onkeep: () => void;
		onsplit: () => void;
	};

	let { motifCount, keeping, onkeep, onsplit }: Props = $props();

	const id = $props.id();
</script>

<section class="split-question" aria-labelledby="{id}-title">
	<div class="main">
		<Info class="icon" size={20} aria-hidden="true" />
		<div class="text">
			<h2 class="title" id="{id}-title">{t('split.question.title', { count: motifCount })}</h2>
			<p class="body">{t('split.question.text')}</p>
		</div>
	</div>
	<div class="actions">
		<Button type="secondary" loading={keeping} onclick={onkeep}>{t('split.question.keep')}</Button>
		<Button type="secondary" disabled={keeping} onclick={onsplit}>{t('split.open')}</Button>
	</div>
</section>

<style>
	.split-question {
		display: flex;
		align-items: center;
		gap: 24px;
		padding: 18px 24px;
		border-radius: var(--radius-lg);
		background: var(--info-soft);
	}

	.main {
		display: flex;
		flex: 1;
		gap: 12px;
		min-width: 0;
	}

	.main :global(.icon) {
		flex-shrink: 0;
		color: var(--info);
	}

	.text {
		display: flex;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
	}

	.title,
	.body {
		margin: 0;
		color: var(--text);
	}

	.title {
		font: 700 17px/1.25 var(--font-heading);
	}

	.body {
		font: 400 14px/1.4 var(--font-body);
	}

	.actions {
		display: flex;
		gap: 10px;
	}

	@media (max-width: 639px) {
		.split-question {
			flex-direction: column;
			align-items: stretch;
			gap: 14px;
			padding: 16px;
		}

		.actions > :global(*) {
			flex: 1 1 auto;
		}
	}
</style>
