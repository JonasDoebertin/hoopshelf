<script lang="ts">
	type Props = {
		label: string;
		checked?: boolean;
		hideLabel?: boolean;
		disabled?: boolean;
		name?: string;
		onchange?: (checked: boolean) => void;
	};

	let {
		label,
		checked = $bindable(false),
		hideLabel = false,
		disabled = false,
		name,
		onchange
	}: Props = $props();
</script>

<label class="toggle" class:disabled>
	<span class="label" class:visually-hidden={hideLabel}>{label}</span>
	<input
		type="checkbox"
		role="switch"
		{name}
		{disabled}
		bind:checked
		onchange={() => onchange?.(checked)}
	/>
</label>

<style>
	.toggle {
		display: inline-flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		min-height: 44px;
		color: var(--text);
		font: 400 15px/1.4 var(--font-body);
		cursor: pointer;
	}

	.toggle.disabled {
		cursor: not-allowed;
		opacity: 0.5;
	}

	input {
		appearance: none;
		position: relative;
		flex-shrink: 0;
		width: 48px;
		height: 28px;
		margin: 0;
		border-radius: var(--radius-pill);
		background: var(--border-strong);
		cursor: inherit;
		transition: background-color 150ms ease;
	}

	input::before {
		content: '';
		position: absolute;
		top: 3px;
		left: 3px;
		width: 22px;
		height: 22px;
		border-radius: 50%;
		background: var(--surface);
		box-shadow: var(--shadow-sm);
		transition: transform 150ms ease;
	}

	input:checked {
		background: var(--accent);
	}

	input:checked::before {
		transform: translateX(20px);
	}

	input:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	@media (prefers-reduced-motion: reduce) {
		input,
		input::before {
			transition: none;
		}
	}
</style>
