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
		class="bottom-sheet"
		aria-labelledby="{id}-title"
		aria-describedby={text ? `${id}-text` : undefined}
		{@attach modal(cancel)}
	>
		<div class="panel">
			<span class="grabber" aria-hidden="true"></span>
			<h2 class="title" class:file-title={fileTitle} id="{id}-title">{title}</h2>
			{#if text}
				<p class="text" id="{id}-text">{text}</p>
			{/if}
			{#if children}
				<div class="content">{@render children()}</div>
			{/if}
			{#if onconfirm}
				<Button
					type={tone === 'danger' ? 'danger' : 'primary'}
					icon={confirmIcon ?? (tone === 'danger' ? Trash2 : undefined)}
					disabled={confirmDisabled}
					loading={confirming}
					wide
					onclick={onconfirm}
				>
					{confirmLabel ?? t('common.confirm')}
				</Button>
			{/if}
			<Button type="secondary" wide data-initial-focus onclick={cancel}>
				{cancelLabel ?? t('common.cancel')}
			</Button>
		</div>
	</dialog>
{/if}

<style>
	.bottom-sheet {
		width: 100%;
		max-width: 100%;
		max-height: 90dvh;
		margin: auto 0 0;
		padding: 0;
		border: 0;
		border-radius: var(--radius-xl) var(--radius-xl) 0 0;
		background: var(--surface);
		box-shadow: var(--shadow-lg);
		color: var(--text);
		overflow: auto;
	}

	.bottom-sheet::backdrop {
		background: color-mix(in srgb, var(--text) 40%, transparent);
	}

	.panel {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 14px;
		padding: 10px 20px calc(34px + env(safe-area-inset-bottom));
	}

	.bottom-sheet[open] {
		animation: slide-up 200ms ease-out;
	}

	.grabber {
		width: 40px;
		height: 5px;
		border-radius: var(--radius-pill);
		background: var(--border-strong);
	}

	.title,
	.text,
	.content {
		width: 100%;
		margin: 0;
	}

	.title {
		font: 700 20px/1.25 var(--font-heading);
	}

	.file-title {
		overflow-wrap: anywhere;
		font: 700 16px/1.3 var(--font-mono);
	}

	.text {
		color: var(--text-muted);
		font: 400 15px/1.45 var(--font-body);
	}

	.content {
		display: flex;
		flex-direction: column;
		gap: 10px;
	}

	@keyframes slide-up {
		from {
			transform: translateY(100%);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.bottom-sheet[open] {
			animation: none;
		}
	}
</style>
