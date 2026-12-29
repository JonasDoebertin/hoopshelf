<script lang="ts">
	type Props = { checked: boolean };

	let { checked }: Props = $props();
</script>

<!-- Only the mark: the row around it is the control. -->
<span class="radio-mark" class:checked aria-hidden="true"></span>

<style>
	.radio-mark {
		flex-shrink: 0;
		width: 20px;
		height: 20px;
		border: 1.5px solid var(--border-input);
		border-radius: 50%;
		background: var(--surface);
	}

	.checked {
		width: 24px;
		height: 24px;
		margin: -2px;
		border: 7px solid var(--accent);
	}
</style>
