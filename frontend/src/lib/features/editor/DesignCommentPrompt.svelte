<script lang="ts">
	import { untrack } from 'svelte';
	import { DESIGN_COMMENT_MAX_LENGTH } from '#lib/api/editing.js';
	import Textarea from '#lib/components/Textarea.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';

	type TextareaInput = Event & { currentTarget: HTMLTextAreaElement };

	type Props = {
		editor: Editor;
		designId: number;
		onclose: () => void;
	};

	let { editor, designId, onclose }: Props = $props();

	const field = $derived(`design-comment:${designId}` as const);
	const commentBefore = untrack(() => editor.designComment(designId));

	/** Each keystroke is stored as she types; Cancel stores the comment she started with again. */
	function close(keep: boolean) {
		if (!keep) editor.setDesignComment(designId, commentBefore);
		void editor.blurField(field);
		onclose();
	}
</script>

<ConfirmPrompt
	open
	title={t('designComment.title', { design: editor.designName(designId) })}
	confirmLabel={t('designComment.done')}
	onconfirm={() => close(true)}
	oncancel={() => close(false)}
>
	<Textarea
		label={t('designItem.comment')}
		value={editor.designComment(designId)}
		maxlength={DESIGN_COMMENT_MAX_LENGTH}
		rows={4}
		data-initial-focus
		oninput={(event: TextareaInput) => editor.setDesignComment(designId, event.currentTarget.value)}
		onfocus={() => editor.focusField(field)}
		onblur={() => void editor.blurField(field)}
	/>
</ConfirmPrompt>
