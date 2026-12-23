<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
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

	/** The phone's bottom sheet words it shorter, as the design draws it. */
	const phone = new MediaQuery('max-width: 639px');
	const counts = $derived({
		designs: t('pattern.designs', { count: designCount }),
		files: t('editor.fileCount', { count: fileCount })
	});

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
	text={t(phone.current ? 'deletePattern.phoneText' : 'deletePattern.text', counts)}
	confirmLabel={phone.current ? t('common.confirm') : t('deletePattern.confirm')}
	cancelLabel={t('common.cancel')}
	confirming={deleting}
	onconfirm={confirm}
/>
