<script lang="ts">
	import Dialog from '#lib/components/Dialog.svelte';
	import PatternLink from '#lib/components/PatternLink.svelte';
	import { formatDate } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { patternPath } from '#lib/navigation.js';
	import { upload } from '#lib/stores/upload.svelte.js';
	import { leaveUploadFor } from './leave-for.js';

	const existing = $derived(upload.phase === 'duplicate' ? upload.existing : null);
</script>

{#if existing}
	{@const path = patternPath(existing)}
	<Dialog
		open
		title={t('upload.duplicate.title')}
		text={t('upload.duplicate.text', {
			name: upload.filename ?? '',
			date: formatDate(existing.created_at)
		})}
		confirmLabel={t('upload.duplicate.open')}
		cancelLabel={t('upload.close')}
		onconfirm={() => leaveUploadFor(path)}
		oncancel={() => upload.dismiss()}
	>
		<PatternLink
			pattern={existing}
			href={path}
			onclick={(event: MouseEvent) => leaveUploadFor(path, event)}
		/>
	</Dialog>
{/if}
