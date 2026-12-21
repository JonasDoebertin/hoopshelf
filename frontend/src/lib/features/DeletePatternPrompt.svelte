<script lang="ts">
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		open?: boolean;
		title: string;
		designCount: number;
		fileCount: number;
		/** Deletes the pattern and answers whether it is gone; the prompt stays open otherwise. */
		ondelete: () => Promise<boolean>;
	};

	let { open = $bindable(false), title, designCount, fileCount, ondelete }: Props = $props();

	let deleting = $state(false);

	async function confirm() {
		deleting = true;
		try {
			if (await ondelete()) open = false;
		} finally {
			deleting = false;
		}
	}
</script>

<ConfirmPrompt
	bind:open
	tone="danger"
	title={t('deletePattern.title', { title })}
	text={t('deletePattern.text', {
		designs: t('pattern.designs', { count: designCount }),
		files: t('editor.fileCount', { count: fileCount })
	})}
	confirmLabel={t('deletePattern.confirm')}
	cancelLabel={t('common.cancel')}
	confirming={deleting}
	onconfirm={confirm}
/>
