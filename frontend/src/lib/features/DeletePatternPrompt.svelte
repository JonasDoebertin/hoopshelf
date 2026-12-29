<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
	import type { PatternDetail } from '#lib/api/patterns.js';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		open?: boolean;
		title: string;
		designCount: number;
		fileCount: number;
		zips: PatternDetail['zips'];
		/** Deletes the pattern and answers whether it is gone; the prompt stays open otherwise. */
		ondelete: () => Promise<boolean>;
	};

	let { open = $bindable(false), title, designCount, fileCount, zips, ondelete }: Props = $props();

	let deleting = $state(false);

	/** The phone's bottom sheet words it shorter, as the design draws it. */
	const phone = new MediaQuery('max-width: 639px');
	const counts = $derived({
		designs: t('pattern.designs', { count: designCount }),
		files: t('editor.fileCount', { count: fileCount })
	});

	/** An original ZIP goes with the last pattern that came from it. */
	const text = $derived.by(() => {
		const base = phone.current ? 'deletePattern.phoneText' : 'deletePattern.text';
		if (zips.some((zip) => zip.other_pattern_count > 0)) {
			if (zips.length > 1) return t(`${base}UsedZipsStay`, counts);
			return t(`${base}ZipStays`, { ...counts, count: zips[0].other_pattern_count });
		}
		if (zips.length > 1) {
			const zipCount = t('deletePattern.zips', { count: zips.length });
			return t(`${base}SeveralZips`, { ...counts, zips: zipCount });
		}
		return t(base, counts);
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
	{text}
	confirmLabel={phone.current ? t('common.confirm') : t('deletePattern.confirm')}
	cancelLabel={t('common.cancel')}
	confirming={deleting}
	onconfirm={confirm}
/>
