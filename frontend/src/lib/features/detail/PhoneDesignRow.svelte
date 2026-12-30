<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import type { components } from '#lib/api/schema.js';
	import { announceCompanionArchive } from '#lib/components/companion-files.js';
	import StitchPreview from '#lib/components/StitchPreview.svelte';
	import { formatDimensions, formatNumber } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		design: components['schemas']['DesignOut'];
	};

	let { design }: Props = $props();

	const nameId = $props.id();
	const file = $derived(design.files.at(0));
	const specs = $derived(
		[
			design.width_mm !== null &&
				design.height_mm !== null &&
				formatDimensions(design.width_mm, design.height_mm),
			design.stitch_count !== null &&
				t('detail.stitchesShort', { stitches: formatNumber(design.stitch_count, 0) })
		]
			.filter(Boolean)
			.join(' · ')
	);
</script>

<article class="phone-design-row" aria-labelledby={nameId}>
	<StitchPreview src={design.thumb_url} alt={design.name} size={60} variant="sunken" />
	<span class="text">
		<span class="name" id={nameId}>{design.name}</span>
		{#if specs}<span class="specs">{specs}</span>{/if}
	</span>
	{#if file}
		<!-- eslint-disable svelte/no-navigation-without-resolve -- downloads come from the API, not from a route -->
		<a
			class="download"
			href={file.download_url}
			download
			onclick={() => announceCompanionArchive(file)}
			aria-label={t('fileRow.download', { file: file.name })}
		>
			<Download size={16} aria-hidden="true" />
			{file.format ?? ''}
		</a>
		<!-- eslint-enable svelte/no-navigation-without-resolve -->
	{/if}
</article>

<style>
	.phone-design-row {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 10px;
		border: 1px solid var(--border);
		border-radius: 14px;
		background: var(--surface);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.name {
		overflow-wrap: anywhere;
		color: var(--text);
		font: 700 15px/1.3 var(--font-body);
	}

	.specs {
		color: var(--text-muted);
		font: 400 12px/1.35 var(--font-body);
	}

	.download {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		gap: 6px;
		height: 44px;
		padding: 0 12px;
		border-radius: 10px;
		background: var(--accent-soft);
		color: var(--accent-ink);
		font: 600 13px/1.3 var(--font-body);
		text-decoration: none;
	}

	.download:hover {
		background: color-mix(in srgb, var(--accent-soft) 85%, var(--accent));
	}

	.download:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
</style>
