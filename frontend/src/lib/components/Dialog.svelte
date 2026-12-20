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
		confirming = false,
		onconfirm,
		oncancel,
		children
	}: ConfirmPromptProps = $props();

	const id = $props.id();

	function cancel() {
		open = false;
		oncancel?.();
	}

	function onclose() {
		if (open) cancel();
	}
</script>

{#if open}
	<dialog
		class="dialog"
		aria-labelledby="{id}-title"
		aria-describedby={text ? `${id}-text` : undefined}
		{onclose}
		{@attach modal}
	>
		<div class="panel">
			<h2 class="title" id="{id}-title">{title}</h2>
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
					icon={tone === 'danger' ? Trash2 : undefined}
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
	.dialog {
		width: 440px;
		max-width: calc(100vw - 32px);
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--text);
		overflow: visible;
	}

	.dialog::backdrop {
		background: color-mix(in srgb, var(--text) 45%, transparent);
	}

	.panel {
		display: flex;
		flex-direction: column;
		gap: 16px;
		padding: 24px;
		border-radius: 20px;
		background: var(--surface);
		box-shadow: var(--shadow-lg);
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
