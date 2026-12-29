<script lang="ts">
	import { type Snippet, tick } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import { modal } from '#lib/a11y/modal.js';
	import Banner from '#lib/components/Banner.svelte';
	import Button from '#lib/components/Button.svelte';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import StickyActionBar from '#lib/components/StickyActionBar.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		title: string;
		/** The page on the phone has a fixed title and names the pattern below it. */
		phoneTitle: string;
		phoneSubtitle: string;
		confirmLabel: string;
		/** The confirm button's label while the task runs. */
		workingLabel: string;
		working: boolean;
		disabled?: boolean;
		/** Says why the confirm button is disabled. */
		hint?: string | null;
		error?: string | null;
		/** Settles once the task is done; `error` then says why it failed. */
		onconfirm: () => Promise<void>;
		onclose: () => void;
		children: Snippet;
	};

	let {
		title,
		phoneTitle,
		phoneSubtitle,
		confirmLabel,
		workingLabel,
		working,
		disabled = false,
		hint = null,
		error = null,
		onconfirm,
		onclose,
		children
	}: Props = $props();

	const fromTablet = new MediaQuery('min-width: 640px');

	/** An error takes the place of the hint. */
	const shownHint = $derived(error ? null : hint);

	let dialog = $state<HTMLDialogElement>();
	let confirmButton = $state<HTMLElement>();

	function cancel() {
		if (!working) onclose();
	}

	/** The button cannot hold focus while the task runs, so the dialog does until it can again. */
	async function confirm() {
		dialog?.focus();
		await onconfirm();
		await tick();
		confirmButton?.focus();
	}
</script>

{#snippet body()}
	<div class="body" class:working inert={working}>{@render children()}</div>
	{#if error}<div class="error"><Banner tone="danger">{error}</Banner></div>{/if}
{/snippet}

{#snippet buttons()}
	<Button type="secondary" disabled={working} onclick={cancel}>{t('common.cancel')}</Button>
	<Button {disabled} loading={working} onclick={confirm} bind:element={confirmButton}>
		{working ? workingLabel : confirmLabel}
	</Button>
{/snippet}

<!-- A dialog from the tablet up, a page of its own on the phone. -->
<dialog
	class="task-dialog"
	tabindex="-1"
	aria-label={title}
	bind:this={dialog}
	{@attach modal(cancel)}
>
	{#if fromTablet.current}
		<div class="panel">
			<h2 class="title">{title}</h2>
			{@render body()}
			<div role="status">
				{#if shownHint}<p class="hint">{shownHint}</p>{/if}
			</div>
			<div class="actions">{@render buttons()}</div>
		</div>
	{:else}
		<div class="page">
			<PhonePageHeader title={phoneTitle} subtitle={phoneSubtitle} onback={cancel} />
			{@render body()}
			<StickyActionBar narrowFirst hint={shownHint}>{@render buttons()}</StickyActionBar>
		</div>
	{/if}
</dialog>

<style>
	/* Only the body scrolls, so the buttons and an error stay in sight. */
	.task-dialog {
		width: 640px;
		max-width: calc(100vw - 32px);
		max-height: calc(100dvh - 32px);
		padding: 0;
		border: 0;
		border-radius: 20px;
		background: var(--surface);
		box-shadow: var(--shadow-lg);
		color: var(--text);
		overflow: hidden;
	}

	.task-dialog:focus {
		outline: none;
	}

	.task-dialog::backdrop {
		background: color-mix(in srgb, var(--text) 45%, transparent);
	}

	.panel,
	.page {
		display: flex;
		flex-direction: column;
	}

	.panel {
		max-height: calc(100dvh - 32px);
	}

	.body {
		display: flex;
		flex: 0 1 auto;
		flex-direction: column;
		gap: 16px;
		min-height: 0;
		padding: 4px 24px;
		overflow-y: auto;
	}

	.body > :global(*) {
		flex-shrink: 0;
	}

	.body.working {
		opacity: 0.5;
	}

	.title {
		margin: 0;
		padding: 24px 24px 12px;
		overflow-wrap: anywhere;
		font: 700 22px/1.25 var(--font-heading);
	}

	.error {
		padding: 12px 24px 0;
	}

	.hint {
		margin: 0;
		padding: 20px 24px 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.actions {
		display: flex;
		justify-content: flex-end;
		gap: 12px;
		padding: 20px 24px 24px;
	}

	@media (max-width: 639px) {
		.task-dialog {
			width: 100%;
			max-width: none;
			height: 100%;
			max-height: none;
			border-radius: 0;
			background: var(--bg);
		}

		.page {
			height: 100%;
		}

		.body {
			flex: 1;
			padding: 16px;
		}

		.error {
			padding: 8px 16px;
		}
	}
</style>
