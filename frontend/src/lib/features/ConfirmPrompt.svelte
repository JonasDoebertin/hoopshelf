<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
	import BottomSheet from '#lib/components/BottomSheet.svelte';
	import Dialog from '#lib/components/Dialog.svelte';
	import type { ConfirmPromptProps } from '#lib/components/confirm-prompt.js';

	let { open = $bindable(false), ...rest }: ConfirmPromptProps = $props();

	const fromTablet = new MediaQuery('min-width: 640px');
</script>

{#if fromTablet.current}
	<Dialog bind:open {...rest} />
{:else}
	<BottomSheet bind:open {...rest} />
{/if}
