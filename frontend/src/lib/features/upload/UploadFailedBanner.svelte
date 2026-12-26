<script lang="ts">
	import Banner from '#lib/components/Banner.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { UploadItem } from '#lib/stores/upload-item.svelte.js';
	import { uploadFailureMessage } from './failure.js';

	type Props = {
		item: UploadItem;
		onclose: () => void;
	};

	let { item, onclose }: Props = $props();
</script>

{#if item.error}
	<div class="failed">
		<Banner
			tone={item.patternId === null ? 'danger' : 'warning'}
			actionLabel={t('upload.close')}
			onaction={onclose}
		>
			{uploadFailureMessage(item.error, item.patternId)}
		</Banner>
	</div>
{/if}

<style>
	.failed {
		width: var(--upload-panel-width, 360px);
		max-width: 100%;
		border-radius: var(--radius-md);
		background: var(--surface);
		box-shadow: var(--shadow-md);
	}
</style>
