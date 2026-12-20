<script lang="ts">
	import { resolve } from '$app/paths';
	import Badge from '#lib/components/Badge.svelte';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const toReview = $derived(data.pattern.status === 'to_review');
</script>

<PhonePageHeader
	title={t('review.title')}
	subtitle={toReview ? t('pattern.toReview') : undefined}
	backHref={resolve('/')}
/>

<div class="review">
	<p class="eyebrow">{t('review.title')}</p>
	<h1 class="type-h1 title">{data.pattern.title}</h1>
	{#if toReview}
		<Badge tone="review">{t('pattern.toReview')}</Badge>
	{/if}
</div>

<style>
	.review {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 8px;
		padding: 24px 16px;
	}

	.eyebrow {
		display: none;
		margin: 0;
		color: var(--text-muted);
		font: 600 14px/1.4 var(--font-body);
	}

	.title {
		margin: 0;
	}

	@media (min-width: 640px) {
		.review {
			padding: 28px 32px;
		}

		.eyebrow {
			display: block;
		}
	}

	@media (min-width: 1200px) {
		.review {
			padding: 36px 64px;
		}
	}
</style>
