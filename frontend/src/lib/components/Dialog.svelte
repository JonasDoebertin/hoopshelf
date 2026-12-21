<script lang="ts">
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { modal } from '#lib/a11y/modal.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import Button from './Button.svelte';
	import type { ConfirmPromptProps } from './confirm-prompt.js';

	let {
		open = $bindable(false),
		title,
		text,
		confirmLabel,
		cancelLabel,
		tone = 'default',
		confirmIcon,
		confirmDisabled = false,
		fileTitle = false,
		confirming = false,
		onconfirm,
		oncancel,
		children
	}: ConfirmPromptProps = $props();

	const id = $props.id();

	function cancel() {
		if (!open || confirming) return;
		open = false;
		oncancel?.();
	}
</script>

{#if open}
	<dialog
		class="dialog"
		aria-labelledby="{id}-title"
		aria-describedby={text ? `${id}-text` : undefined}
		{@attach modal(cancel)}
	>
		<div class="panel">
			<h2 class="title" class:file-title={fileTitle} id="{id}-title">{title}</h2>
			{#if text}
				<p class="text" id="{id}-text">{text}</p>
			{/if}
			{@render children?.()}
			<div class="actions">
				<Button type="secondary" data-initial-focus onclick={cancel}>
					{cancelLabel ?? t('common.cancel')}
				</Button>
				<Button
					type={tone === 'danger' ? 'danger' : 'primary'}
					icon={confirmIcon ?? (tone === 'danger' ? Trash2 : undefined)}
					disabled={confirmDisabled}
					loading={confirming}
					onclick={onconfirm}
				>
					{confirmLabel ?? t('common.confirm')}
				</Button>
			</div>
		</div>
	</dialog>
{/if}

<style>
	.file-title {
		overflow-wrap: anywhere;
		font-family: var(--font-mono);
	}

	.dialog {
		width: 440px;
		max-width: calc(100vw - 32px);
		max-height: calc(100dvh - 32px);
		padding: 0;
		border: 0;
		border-radius: 20px;
		background: var(--surface);
		box-shadow: var(--shadow-lg);
		color: var(--text);
		overflow: auto;
	}

	.dialog::backdrop {
		background: color-mix(in srgb, var(--text) 45%, transparent);
	}

	.panel {
		display: flex;
		flex-direction: column;
		gap: 16px;
		padding: 24px;
	}

	.title {
		margin: 0;
		font: 700 22px/1.25 var(--font-heading);
	}

	.text {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.45 var(--font-body);
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		gap: 12px;
		padding-top: 8px;
	}
</style>
