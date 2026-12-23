<script lang="ts">
	import { resolve } from '$app/paths';
	import type { Licenses } from '#lib/api/about.js';
	import LicenseRow from '#lib/components/LicenseRow.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		groups: Licenses['groups'];
		/** The level of the group names, one below the title the list sits under. */
		headingLevel: 2 | 3;
	};

	let { groups, headingLevel }: Props = $props();

	const filledGroups = $derived(groups.filter((group) => group.packages.length > 0));
</script>

<div class="license-list">
	<p class="intro">{t('settings.licenses.intro')}</p>
	{#each filledGroups as group (group.id)}
		<section class="group" aria-labelledby="group-{group.id}">
			<svelte:element this={`h${headingLevel}`} class="head" id="group-{group.id}">
				<span class="group-title">{t(`settings.licenses.group.${group.id}`)}</span>
				<span class="group-kind">{t(`settings.licenses.group.${group.id}Kind`)}</span>
			</svelte:element>
			<div class="rows">
				{#each group.packages as pkg (pkg.id)}
					<LicenseRow
						name={pkg.name}
						version={pkg.version}
						license={pkg.license}
						href={resolve('/settings/licenses/[id=integer]', { id: pkg.id })}
					/>
				{/each}
			</div>
		</section>
	{/each}
</div>

<style>
	.license-list {
		display: flex;
		flex-direction: column;
		gap: 24px;
	}

	.intro {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.45 var(--font-body);
	}

	.head {
		display: flex;
		align-items: baseline;
		gap: 8px;
		margin: 0;
		padding-bottom: 6px;
		border-bottom: 1px solid var(--border);
	}

	.group-title {
		color: var(--text);
		font: 700 14px/1.3 var(--font-body);
	}

	.group-kind {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.rows {
		display: flex;
		flex-direction: column;
	}

	@media (max-width: 639px) {
		.license-list {
			gap: 20px;
		}

		.group {
			display: flex;
			flex-direction: column;
			gap: 6px;
		}

		.head {
			padding-bottom: 0;
			border-bottom: 0;
		}

		.group-title,
		.group-kind {
			color: var(--text-muted);
			font-size: 13px;
		}

		.rows {
			overflow: hidden;
			border: 1px solid var(--border);
			border-radius: 14px;
			background: var(--surface);
		}

		.rows :global(.license-row:last-child) {
			border-bottom: 0;
		}
	}
</style>
