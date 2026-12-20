<script lang="ts">
	import Banner from '#lib/components/Banner.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { upload } from '#lib/stores/upload.svelte.js';
	import { uploadFailureMessage } from './failure.js';

	const patternId = $derived(upload.job?.pattern_id ?? null);
</script>

{#if upload.error}
	<div class="failed">
		<Banner
			tone={patternId === null ? 'danger' : 'warning'}
			actionLabel={t('upload.close')}
			onaction={() => upload.dismiss()}
		>
			{uploadFailureMessage(upload.error, patternId)}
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
