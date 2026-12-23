<script lang="ts">
	type Props = {
		label: string;
		value: string;
		/** Makes the value a link. */
		href?: string;
		/** The link leaves Hoopshelf and opens in a new tab. */
		external?: boolean;
	};

	let { label, value, href, external = false }: Props = $props();
</script>

<div class="fact-row">
	<span class="label">{label}</span>
	{#if href}
		<!-- eslint-disable svelte/no-navigation-without-resolve -- callers pass resolved paths -->
		<a
			class="value link touch-target"
			{href}
			target={external ? '_blank' : undefined}
			rel={external ? 'noopener noreferrer' : undefined}
		>
			{value}
		</a>
		<!-- eslint-enable svelte/no-navigation-without-resolve -->
	{:else}
		<span class="value">{value}</span>
	{/if}
</div>

<style>
	.fact-row {
		display: flex;
		align-items: center;
		gap: 16px;
		min-height: 48px;
		border-bottom: 1px solid var(--border);
	}

	.label {
		flex-shrink: 0;
		width: 140px;
		color: var(--text-muted);
		font: 400 15px/1.35 var(--font-body);
	}

	.value {
		min-width: 0;
		color: var(--text);
		font: 600 15px/1.35 var(--font-body);
		overflow-wrap: anywhere;
	}

	.link {
		color: var(--accent-ink);
		text-decoration: none;
	}

	.link:hover {
		text-decoration: underline;
	}

	.link:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 2px;
	}

	@media (max-width: 639px) {
		.fact-row {
			flex-direction: column;
			align-items: flex-start;
			justify-content: center;
			gap: 2px;
			padding: 10px 0;
		}

		.label {
			width: auto;
		}
	}
</style>
