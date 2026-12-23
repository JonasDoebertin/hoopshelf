<script lang="ts">
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Badge from './Badge.svelte';

	type Props = {
		name: string;
		version: string;
		license: string;
		href: string;
	};

	let { name, version, license, href }: Props = $props();
</script>

<!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- callers pass resolved paths -->
<a class="license-row" {href}>
	<span class="name">{name}</span>
	<span class="meta">
		<span class="version">{version}</span>
		<Badge>{license}</Badge>
	</span>
	<ChevronRight class="chevron" size={18} aria-hidden="true" />
</a>

<style>
	.license-row {
		display: flex;
		align-items: center;
		gap: 12px;
		min-height: 52px;
		padding: 0 8px 0 0;
		border-bottom: 1px solid var(--border);
		color: var(--text);
		text-decoration: none;
	}

	.license-row:hover {
		background: var(--surface-sunken);
	}

	.license-row:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}

	.name {
		min-width: 0;
		font: 500 15px/1.35 var(--font-body);
		overflow-wrap: anywhere;
	}

	.meta {
		display: contents;
	}

	.version {
		margin-right: auto;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-mono);
	}

	.license-row :global(.chevron) {
		flex-shrink: 0;
		color: var(--text-muted);
	}

	@media (max-width: 639px) {
		.license-row {
			display: grid;
			grid-template-columns: minmax(0, 1fr) auto;
			grid-template-areas:
				'name chevron'
				'meta chevron';
			align-items: center;
			gap: 4px 10px;
			padding: 10px 14px;
		}

		.name {
			grid-area: name;
		}

		.meta {
			display: flex;
			grid-area: meta;
			align-items: center;
			gap: 8px;
		}

		.version {
			margin-right: 0;
		}

		.license-row :global(.chevron) {
			grid-area: chevron;
		}
	}
</style>
