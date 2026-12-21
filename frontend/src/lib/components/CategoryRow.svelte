<script lang="ts">
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { t } from '#lib/i18n/index.svelte.js';
	import Button from './Button.svelte';
	import Field from './Field.svelte';
	import IconButton from './IconButton.svelte';

	type Props = {
		name: string;
		patternCount: number;
		/** Marks the row a dialog is about to delete. */
		deleting?: boolean;
		onrename: () => void;
		ondelete: () => void;
		/** Shows the name in a field, saved with Enter and dropped with Escape. */
		editing?: boolean;
		draft?: string;
		error?: string;
		saving?: boolean;
		onsave?: () => void;
		oncancel?: () => void;
	};

	let {
		name,
		patternCount,
		deleting = false,
		onrename,
		ondelete,
		editing = false,
		draft = $bindable(''),
		error,
		saving = false,
		onsave,
		oncancel
	}: Props = $props();

	const canSave = $derived(draft.trim().length > 0 && !saving);

	function handleKey(event: KeyboardEvent) {
		if (event.key === 'Enter') {
			event.preventDefault();
			if (canSave) onsave?.();
		} else if (event.key === 'Escape') {
			event.preventDefault();
			oncancel?.();
		}
	}

	function focusAndSelect(input: HTMLInputElement) {
		input.focus();
		input.select();
	}
</script>

<li class="category-row" class:editing class:deleting>
	{#if editing}
		<div class="field">
			<Field
				label={t('settings.categories.name')}
				labelHidden
				bind:value={draft}
				{error}
				maxlength={60}
				autocomplete="off"
				onkeydown={handleKey}
				{@attach focusAndSelect}
			/>
		</div>
		<div class="edit-actions">
			<Button type="secondary" size="sm" disabled={saving} onclick={oncancel}>
				{t('common.cancel')}
			</Button>
			<Button size="sm" loading={saving} disabled={!canSave} onclick={onsave}>
				{t('settings.categories.save')}
			</Button>
		</div>
	{:else}
		<span class="text">
			<span class="name">{name}</span>
			<span class="count">{t('settings.categories.patternCount', { count: patternCount })}</span>
		</span>
		<IconButton
			icon={Pencil}
			label={t('settings.categories.rename', { name })}
			variant="plain"
			tone="muted"
			onclick={onrename}
		/>
		<IconButton
			icon={Trash2}
			label={t('settings.categories.delete', { name })}
			variant="plain"
			tone="danger"
			onclick={ondelete}
		/>
	{/if}
</li>

<style>
	.category-row {
		display: flex;
		align-items: center;
		gap: 6px;
		min-height: 56px;
		padding: 0 4px 0 16px;
		border-bottom: 1px solid var(--border);
		background: var(--surface);
	}

	.category-row:last-child {
		border-bottom: 0;
	}

	.category-row.editing {
		gap: 10px;
		padding: 6px 8px 6px 16px;
		background: var(--accent-soft);
	}

	.category-row.deleting {
		background: var(--danger-soft);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		min-width: 0;
	}

	.name {
		overflow-wrap: anywhere;
		color: var(--text);
		font: 600 15px/1.35 var(--font-body);
	}

	.count {
		color: var(--text-muted);
		font: 400 13px/1.35 var(--font-body);
	}

	.field {
		flex: 1;
		min-width: 0;
	}

	.edit-actions {
		display: flex;
		flex-shrink: 0;
		align-self: flex-start;
		gap: 10px;
		padding-top: 4px;
	}

	@media (min-width: 640px) {
		.category-row {
			gap: 10px;
			padding: 0 8px 0 16px;
		}

		.text {
			flex-direction: row;
			align-items: baseline;
			gap: 10px;
		}

		.name {
			flex: 1;
		}

		.count {
			font-size: 14px;
		}
	}
</style>
