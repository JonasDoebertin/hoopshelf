<script lang="ts">
	import { hasPendingSuggestion } from '#lib/api/suggestions.js';
	import Banner from '#lib/components/Banner.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';

	type Props = { editor: Editor };

	let { editor }: Props = $props();

	const ai = $derived(editor.pattern.ai);
</script>

{#if editor.suggestionsComing}
	<Banner tone="info">{t('editor.ai.coming')}</Banner>
{:else if ai?.status === 'failed'}
	<Banner tone="warning">{t('editor.ai.failed')}</Banner>
{:else if hasPendingSuggestion(ai)}
	<Banner tone="info">{t('editor.ai.banner')}</Banner>
{/if}
