<script lang="ts">
	import type { LucideIcon } from '@lucide/svelte';
	import type { HTMLAnchorAttributes, HTMLButtonAttributes } from 'svelte/elements';

	type CommonProps = {
		icon: LucideIcon;
		label: string;
		variant?: 'outlined' | 'plain' | 'accent';
		size?: 44 | 40 | 36;
		tone?: 'default' | 'muted' | 'danger';
	};

	type ButtonProps = CommonProps &
		Omit<HTMLButtonAttributes, 'children'> & {
			href?: undefined;
			download?: undefined;
			element?: HTMLButtonElement;
		};

	type LinkProps = CommonProps &
		Omit<HTMLAnchorAttributes, 'children' | 'download'> & {
			href: string;
			/** Makes the link download its target under the name the server gives. */
			download?: boolean;
			element?: HTMLAnchorElement;
		};

	type Props = ButtonProps | LinkProps;

	let {
		icon: Icon,
		label,
		variant = 'outlined',
		size = 44,
		tone = 'default',
		download = false,
		element = $bindable(),
		...rest
	}: Props = $props();
</script>

{#if rest.href !== undefined}
	<!-- eslint-disable svelte/no-navigation-without-resolve -- callers pass resolved paths -->
	<a
		{...rest as HTMLAnchorAttributes}
		bind:this={element}
		download={download ? '' : undefined}
		class="icon-button {variant} {tone}"
		class:touch-target={size < 44}
		style:--size="{size}px"
		aria-label={label}
		title={label}
	>
		<Icon size={20} aria-hidden="true" />
	</a>
	<!-- eslint-enable svelte/no-navigation-without-resolve -->
{:else}
	<button
		{...rest as HTMLButtonAttributes}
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
{/if}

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

	@media (prefers-reduced-motion: no-preference) {
		.icon-button {
			transition: background-color 120ms ease;
		}
	}
</style>
