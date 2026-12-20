<script lang="ts">
	import type { LucideIcon } from '@lucide/svelte';
	import type { HTMLButtonAttributes } from 'svelte/elements';

	type Props = Omit<HTMLButtonAttributes, 'children'> & {
		icon: LucideIcon;
		label: string;
		variant?: 'outlined' | 'plain' | 'accent';
		size?: 44 | 40 | 36;
		tone?: 'default' | 'muted' | 'danger';
		element?: HTMLButtonElement;
	};

	let {
		icon: Icon,
		label,
		variant = 'outlined',
		size = 44,
		tone = 'default',
		element = $bindable(),
		...rest
	}: Props = $props();
</script>

<button
	{...rest}
	bind:this={element}
	type="button"
	class="icon-button {variant} {tone}"
	class:touch-target={size < 44}
	style:--size="{size}px"
	aria-label={label}
	title={label}
>
	<Icon size={20} aria-hidden="true" />
</button>

<style>
	.icon-button {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: var(--size);
		height: var(--size);
		padding: 0;
		border: 1px solid transparent;
		border-radius: 10px;
		background: transparent;
		color: var(--text);
		cursor: pointer;
		transition: background-color 120ms ease;
	}

	.icon-button:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.icon-button:disabled {
		cursor: not-allowed;
		opacity: 0.5;
	}

	.outlined {
		background: var(--surface);
		border-color: var(--border);
	}

	.outlined:hover:not(:disabled),
	.plain:hover:not(:disabled) {
		background: var(--surface-sunken);
	}

	.muted {
		color: var(--text-muted);
	}

	.danger {
		color: var(--danger);
	}

	.accent {
		background: var(--accent);
		color: var(--text-inverse);
	}

	.accent:hover:not(:disabled) {
		background: var(--accent-hover);
	}
</style>
