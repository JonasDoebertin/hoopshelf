<script lang="ts">
	import RadioMark from './RadioMark.svelte';

	type Props = {
		/** The radio group this choice belongs to. */
		name: string;
		label: string;
		detail: string;
		selected: boolean;
		onselect: () => void;
	};

	let { name, label, detail, selected, onselect }: Props = $props();
</script>

<label class="choice-row" class:selected>
	<input type="radio" class="visually-hidden" {name} checked={selected} onchange={onselect} />
	<RadioMark checked={selected} />
	<span class="text">
		<span class="label">{label}</span>
		<span class="detail">{detail}</span>
	</span>
</label>

<style>
	.choice-row {
		position: relative;
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 11px 14px;
		border: 1px solid var(--border);
		border-radius: var(--radius-md);
		background: var(--surface);
		cursor: pointer;
	}

	.choice-row:hover:not(.selected) {
		border-color: var(--border-strong);
	}

	.selected {
		border-color: var(--accent);
		background: var(--accent-soft);
		box-shadow: inset 0 0 0 1px var(--accent);
	}

	.choice-row:has(input:focus-visible) {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.label {
		color: var(--text);
		font: 600 15px/1.3 var(--font-body);
	}

	.detail {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}
</style>
