<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { LucideIcon } from '@lucide/svelte';
	import type { HTMLAttributes } from 'svelte/elements';

	type Props = Omit<HTMLAttributes<HTMLElement>, 'children' | 'class' | 'onclick'> & {
		children: Snippet;
		type?: 'primary' | 'secondary' | 'ghost' | 'danger';
		size?: 'md' | 'sm';
		icon?: LucideIcon;
		loading?: boolean;
		disabled?: boolean;
		submit?: boolean;
		href?: string;
		/** Makes a link download its target instead of opening it. */
		download?: boolean;
		wide?: boolean;
		onclick?: (event: MouseEvent) => void;
		element?: HTMLElement;
	};

	let {
		children,
		type = 'primary',
		size = 'md',
		icon: Icon,
		loading = false,
		disabled = false,
		submit = false,
		href,
		download = false,
		wide = false,
		onclick,
		element = $bindable(),
		...rest
	}: Props = $props();
</script>

{#snippet content()}
	{#if loading}
		<span class="spinner" aria-hidden="true"></span>
	{:else if Icon}
		<Icon size={18} aria-hidden="true" />
	{/if}
	{@render children()}
{/snippet}

{#if href && !disabled && !loading}
	<!-- eslint-disable svelte/no-navigation-without-resolve -- callers pass resolved paths -->
	<a
		bind:this={element}
		{...rest}
		class="button {type} {size}"
		class:wide
		class:touch-target={size === 'sm'}
		{href}
		download={download ? '' : undefined}
		{onclick}
	>
		{@render content()}
	</a>
	<!-- eslint-enable svelte/no-navigation-without-resolve -->
{:else}
	<button
		bind:this={element}
		{...rest}
		class="button {type} {size}"
		class:wide
		class:loading
		class:touch-target={size === 'sm'}
		type={submit ? 'submit' : 'button'}
		disabled={disabled || loading}
		aria-busy={loading ? 'true' : undefined}
		{onclick}
	>
		{@render content()}
	</button>
{/if}

<style>
	.button {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		gap: 8px;
		border: 1px solid transparent;
		border-radius: 10px;
		font-family: var(--font-body);
		font-weight: 600;
		line-height: 1.2;
		text-decoration: none;
		white-space: nowrap;
		cursor: pointer;
		transition:
			background-color 120ms ease,
			border-color 120ms ease;
	}

	.button:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.md {
		height: var(--button-height, 44px);
		padding: 0 18px;
		font-size: 15px;
	}

	.sm {
		height: 36px;
		padding: 0 14px;
		font-size: 14px;
	}

	.wide {
		width: 100%;
	}

	.primary {
		background: var(--accent);
		color: var(--text-inverse);
	}

	.primary:hover:not(:disabled) {
		background: var(--accent-hover);
	}

	.secondary {
		background: var(--surface);
		border-color: var(--border-strong);
		color: var(--text);
	}

	.secondary:hover:not(:disabled) {
		background: var(--surface-sunken);
	}

	.ghost {
		background: transparent;
		color: var(--accent-ink);
	}

	.ghost:hover:not(:disabled) {
		background: var(--accent-soft);
	}

	.danger {
		background: var(--danger);
		color: var(--text-inverse);
	}

	.danger:hover:not(:disabled) {
		background: color-mix(in srgb, var(--danger) 88%, black);
	}

	.button:disabled {
		cursor: not-allowed;
		opacity: 0.5;
	}

	.button.loading {
		cursor: progress;
		opacity: 0.85;
	}

	.spinner {
		width: 16px;
		height: 16px;
		border: 2.5px solid currentColor;
		border-left-color: transparent;
		border-radius: 50%;
		animation: spin 800ms linear infinite;
	}

	@media (prefers-reduced-motion: reduce) {
		.spinner {
			animation-duration: 2400ms;
		}
	}

	@keyframes spin {
		to {
			transform: rotate(360deg);
		}
	}
</style>
