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
		class="bottom-sheet"
		aria-labelledby="{id}-title"
		aria-describedby={text ? `${id}-text` : undefined}
		{onclose}
		{@attach modal}
	>
		<div class="panel">
			<span class="grabber" aria-hidden="true"></span>
			<h2 class="title" id="{id}-title">{title}</h2>
			{#if text}
				<p class="text" id="{id}-text">{text}</p>
			{/if}
			{#if children}
				<div class="content">{@render children()}</div>
			{/if}
			<Button
				type={tone === 'danger' ? 'danger' : 'primary'}
				icon={tone === 'danger' ? Trash2 : undefined}
				loading={confirming}
				wide
				onclick={onconfirm}
			>
				{confirmLabel ?? t('common.confirm')}
			</Button>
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
		background: transparent;
		color: var(--text);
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
		border-radius: var(--radius-xl) var(--radius-xl) 0 0;
		background: var(--surface);
		box-shadow: var(--shadow-lg);
	}

	.bottom-sheet[open] .panel {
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
		.bottom-sheet[open] .panel {
			animation: none;
		}
	}
</style>
