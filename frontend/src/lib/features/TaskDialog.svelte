<script lang="ts">
	import type { Snippet } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import { modal } from '#lib/a11y/modal.js';
	import Banner from '#lib/components/Banner.svelte';
	import Button from '#lib/components/Button.svelte';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import StickyActionBar from '#lib/components/StickyActionBar.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		title: string;
		confirmLabel: string;
		/** The confirm button's label while the task runs. */
		workingLabel: string;
		working: boolean;
		disabled?: boolean;
		error?: string | null;
		onconfirm: () => void;
		onclose: () => void;
		children: Snippet;
	};

	let {
		title,
		confirmLabel,
		workingLabel,
		working,
		disabled = false,
		error = null,
		onconfirm,
		onclose,
		children
	}: Props = $props();

	const fromTablet = new MediaQuery('min-width: 640px');

	function cancel() {
		if (!working) onclose();
	}
</script>

{#snippet body()}
	<div class="body" class:working inert={working}>{@render children()}</div>
	{#if error}<Banner tone="danger">{error}</Banner>{/if}
{/snippet}

{#snippet buttons()}
	<Button type="secondary" disabled={working} onclick={cancel}>{t('common.cancel')}</Button>
	<Button {disabled} loading={working} onclick={onconfirm}>
		{working ? workingLabel : confirmLabel}
	</Button>
{/snippet}

<!-- A dialog from the tablet up, a page of its own on the phone. -->
<dialog class="task-dialog" aria-label={title} {@attach modal(cancel)}>
	{#if fromTablet.current}
		<div class="panel">
			<h2 class="title">{title}</h2>
			{@render body()}
			<div class="actions">{@render buttons()}</div>
		</div>
	{:else}
		<div class="page">
			<PhonePageHeader {title} onback={cancel} />
			<div class="page-body">{@render body()}</div>
			<StickyActionBar narrowFirst>{@render buttons()}</StickyActionBar>
		</div>
	{/if}
</dialog>

<style>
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
		overflow: auto;
	}

	.task-dialog::backdrop {
		background: color-mix(in srgb, var(--text) 45%, transparent);
	}

	.panel,
	.body,
	.page-body {
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.panel {
		padding: 24px;
	}

	.body.working {
		opacity: 0.5;
	}

	.title {
		margin: 0;
		overflow-wrap: anywhere;
		font: 700 22px/1.25 var(--font-heading);
	}

	.actions {
		display: flex;
		justify-content: flex-end;
		gap: 12px;
		padding-top: 8px;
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
			display: flex;
			flex-direction: column;
			min-height: 100%;
		}

		.page-body {
			flex: 1;
			padding: 16px;
		}
	}
</style>
