<script lang="ts">
	import Check from '@lucide/svelte/icons/check';

	type Props = {
		checked: boolean;
		size?: 24 | 28;
	};

	let { checked, size = 24 }: Props = $props();
</script>

<!-- Only the mark: the row or card around it is the control. -->
<span class="checkbox" class:checked style:--size="{size}px" aria-hidden="true">
	{#if checked}<Check size={16} strokeWidth={2.5} />{/if}
</span>

<style>
	.checkbox {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: var(--size);
		height: var(--size);
		border: 1.5px solid var(--border-input);
		border-radius: 7px;
		background: var(--surface);
	}

	.checked {
		border-color: var(--surface);
		background: var(--accent);
		color: var(--text-inverse);
	}
</style>
