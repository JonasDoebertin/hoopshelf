<script lang="ts">
	import { hasPendingSuggestion } from '#lib/api/suggestions.js';
	import Banner from '#lib/components/Banner.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';

	type Props = {
		editor: Editor;
		/** A failed request matters while she can ask again, and in the review that made it. */
		showFailure: boolean;
	};

	let { editor, showFailure }: Props = $props();

	const ai = $derived(editor.pattern.ai);
	const notice = $derived.by(() => {
		if (editor.suggestionsComing) return { tone: 'info' as const, text: t('editor.ai.coming') };
		if (showFailure && ai?.error_code) {
			return { tone: 'warning' as const, text: t('editor.ai.failed') };
		}
		if (hasPendingSuggestion(ai)) return { tone: 'info' as const, text: t('editor.ai.banner') };
		return null;
	});
</script>

<!-- Stays in place, so screen readers announce each notice once as it arrives. -->
<div class="ai-suggestions" class:empty={notice === null} role="status">
	{#if notice}
		<Banner tone={notice.tone} live={false}>{notice.text}</Banner>
	{/if}
</div>

<style>
	.ai-suggestions.empty {
		margin-bottom: -20px;
	}

	@media (max-width: 639px) {
		.ai-suggestions.empty {
			margin-bottom: -16px;
		}
	}
</style>
