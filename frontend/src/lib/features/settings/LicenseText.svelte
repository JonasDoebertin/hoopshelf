<script lang="ts">
	import type { LicenseDetail } from '#lib/api/about.js';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		/** Without one the license could not be found. */
		license: LicenseDetail | null;
	};

	let { license }: Props = $props();
</script>

<div class="license-text">
	{#if license}
		<pre class="text">{license.text}</pre>
	{:else}
		<p class="not-found">{t('error.license_not_found')}</p>
	{/if}
</div>

<style>
	.license-text {
		padding: 16px;
		border-radius: 12px;
		background: var(--surface-sunken);
	}

	.text {
		margin: 0;
		color: var(--text);
		font: 400 13px/1.6 var(--font-mono);
		white-space: pre-wrap;
		overflow-wrap: anywhere;
	}

	.not-found {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.45 var(--font-body);
	}
</style>
