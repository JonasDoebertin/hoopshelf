<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import ExternalLink from '@lucide/svelte/icons/external-link';
	import type { components } from '#lib/api/schema.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import ActionMenu from './ActionMenu.svelte';
	import { FILE_MENU_WIDTH, type ActionMenuItem } from './action-menu.js';
	import { announceCompanionArchive } from './companion-files.js';
	import IconButton from './IconButton.svelte';
	import { isInstruction } from './instruction-files.js';

	type Props = {
		file: components['schemas']['FileOut'];
		/** Without actions a PDF opens in the browser's viewer and every other file downloads. */
		actions?: ActionMenuItem[];
		/** Offers the actions somewhere else, such as a bottom sheet on the phone. */
		onactions?: () => void;
	};

	let { file, actions, onactions }: Props = $props();

	const viewUrl = $derived(isInstruction(file) ? file.view_url : null);
</script>

{#if onactions}
	<IconButton
		icon={Ellipsis}
		label={t('fileRow.actions', { file: file.name })}
		variant="plain"
		aria-haspopup="dialog"
		onclick={onactions}
	/>
{:else if actions}
	<ActionMenu
		items={actions}
		label={t('fileRow.actions', { file: file.name })}
		width={FILE_MENU_WIDTH}
	/>
{:else if viewUrl}
	<IconButton
		icon={ExternalLink}
		label={t('documentPreview.open', { file: file.name })}
		variant="plain"
		href={viewUrl}
		target="_blank"
		rel="noopener"
	/>
{:else}
	<IconButton
		icon={Download}
		label={t('fileRow.download', { file: file.name })}
		variant="plain"
		href={file.download_url}
		download
		onclick={() => announceCompanionArchive(file)}
	/>
{/if}
