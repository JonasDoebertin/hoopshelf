<script lang="ts">
	import ArrowRightLeft from '@lucide/svelte/icons/arrow-right-left';
	import BottomSheet from '#lib/components/BottomSheet.svelte';
	import DesignPicker from '#lib/components/DesignPicker.svelte';
	import type { DesignPickerProps, PickTarget } from '#lib/components/design-picker.js';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = Omit<DesignPickerProps, 'onchoose' | 'selected'> & {
		onmove: (target: PickTarget) => void;
		onclose: () => void;
	};

	let { onmove, onclose, ...picker }: Props = $props();

	let open = $state(true);
	let chosen = $state<PickTarget>();

	const target = $derived(chosen ?? picker.likelyMatchId ?? undefined);
	const targetName = $derived.by(() => {
		if (target === 'other') return t('editor.files.other');
		const design = picker.designs.find((candidate) => candidate.id === target);
		return design ? picker.nameOf(design) : '';
	});

	function choose(next: PickTarget) {
		chosen = next;
	}

	function move() {
		if (target === undefined) return;
		open = false;
		onmove(target);
		onclose();
	}
</script>

<BottomSheet
	bind:open
	title={t('moveSheet.title')}
	confirmLabel={target === undefined
		? t('moveSheet.title')
		: t('moveSheet.confirm', { target: targetName })}
	confirmIcon={ArrowRightLeft}
	confirmDisabled={target === undefined}
	cancelLabel={t('common.cancel')}
	onconfirm={move}
	oncancel={onclose}
>
	<div class="picker">
		<DesignPicker {...picker} selecting selected={target} focusFilter={false} onchoose={choose} />
	</div>
</BottomSheet>

<style>
	.picker {
		display: flex;
		flex-direction: column;
		--picker-list-max-height: 36dvh;
	}
</style>
