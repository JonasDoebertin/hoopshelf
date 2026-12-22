<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import Banner from '#lib/components/Banner.svelte';
	import Button from '#lib/components/Button.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	const NOT_FOUND = 404;

	const onPatternRoute = $derived(page.route.id?.startsWith('/patterns/') ?? false);
</script>

<div class="error-page">
	{#if page.status === NOT_FOUND}
		<EmptyState level={1} title={onPatternRoute ? t('notFound.pattern') : t('error.not_found')}>
			<Button type="secondary" href={resolve('/')}>{t('notFound.back')}</Button>
		</EmptyState>
	{:else}
		<div class="load-failed">
			<Banner
				tone="danger"
				actionLabel={t('loadFailed.retry')}
				onaction={() => void invalidateAll()}
			>
				{t('loadFailed.text')}
			</Banner>
		</div>
	{/if}
</div>

<style>
	.error-page {
		display: flex;
		flex: 1;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		padding: 24px 16px;
		--empty-state-padding: 24px 16px;
	}

	.load-failed {
		width: 100%;
		max-width: 560px;
	}

	@media (min-width: 640px) {
		.error-page {
			padding: 32px 48px 120px;
			--empty-state-padding: 32px;
		}
	}
</style>
