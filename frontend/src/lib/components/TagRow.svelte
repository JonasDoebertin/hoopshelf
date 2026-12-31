<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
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
		maxlength?: number;
		error?: string;
		/** Says that another tag has this name; saving then merges the two. */
		mergeHint?: string;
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
		maxlength,
		error,
		mergeHint,
		saving = false,
		onsave,
		oncancel
	}: Props = $props();

	const id = $props.id();
	const forMouse = new MediaQuery('min-width: 1200px');
	const buttonSize = $derived(forMouse.current ? 'sm' : 'md');
	const message = $derived(error ?? mergeHint);
	const canSave = $derived(draft.trim().length > 0 && !saving);

	let row = $state<HTMLElement>();
	let wasEditing = false;

	/** The field goes away with the focus in it, which would otherwise start at the page top. */
	$effect(() => {
		if (wasEditing && !editing && document.activeElement === document.body) {
			row?.querySelector('button')?.focus({ preventScroll: true });
		}
		wasEditing = editing;
	});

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

<li class="tag-row" bind:this={row}>
	{#if editing}
		<div class="edit">
			<div class="field">
				<Field
					label={t('settings.tags.name')}
					labelHidden
					bind:value={draft}
					invalid={Boolean(error)}
					describedBy={message ? `${id}-message` : undefined}
					{maxlength}
					autocomplete="off"
					onkeydown={handleKey}
					{@attach focusAndSelect}
				/>
			</div>
			<div class="actions">
				<Button type="secondary" size={buttonSize} disabled={saving} onclick={oncancel}>
					{t('common.cancel')}
				</Button>
				<Button size={buttonSize} loading={saving} disabled={!canSave} onclick={onsave}>
					{mergeHint ? t('settings.tags.merge') : t('settings.tags.save')}
				</Button>
			</div>
			<div class="message" aria-live="polite">
				{#if message}
					<p id="{id}-message" class:error={Boolean(error)}>{message}</p>
				{/if}
			</div>
		</div>
	{:else}
		<div class="view" class:deleting>
			<span class="text">
				<span class="name" title={name}>{name}</span>
				<span class="count">{t('settings.tags.patternCount', { count: patternCount })}</span>
			</span>
			<IconButton
				icon={Pencil}
				label={t('settings.tags.rename', { name })}
				variant="plain"
				tone="muted"
				onclick={onrename}
			/>
			<IconButton
				icon={Trash2}
				label={t('settings.tags.delete', { name })}
				variant="plain"
				tone="danger"
				onclick={ondelete}
			/>
		</div>
	{/if}
</li>

<style>
	.tag-row {
		border-bottom: 1px solid var(--border);
		container-type: inline-size;
	}

	.tag-row:last-child {
		border-bottom: 0;
	}

	.view {
		display: flex;
		align-items: center;
		gap: 6px;
		min-height: 55px;
		padding: 0 4px 0 16px;
		background: var(--surface);
	}

	.view.deleting {
		background: var(--danger-soft);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		min-width: 0;
	}

	.name {
		overflow: hidden;
		color: var(--text);
		font: 600 15px/1.35 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.count {
		flex-shrink: 0;
		color: var(--text-muted);
		font: 400 13px/1.35 var(--font-body);
	}

	.edit {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		column-gap: 10px;
		padding: 6px 8px 6px 16px;
		background: var(--accent-soft);
	}

	.field {
		flex: 1;
		min-width: 0;
	}

	.actions {
		display: flex;
		flex-shrink: 0;
		gap: 10px;
	}

	.message {
		flex-basis: 100%;
	}

	.message p {
		margin: 6px 0 4px;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.message p.error {
		color: var(--danger);
	}

	@container (max-width: 459px) {
		.field {
			flex-basis: 100%;
		}

		.actions {
			flex-shrink: 1;
			flex-wrap: wrap;
			justify-content: flex-end;
			order: 1;
			width: 100%;
			margin-top: 10px;
		}
	}

	@media (min-width: 640px) {
		.view {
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

	@media (min-width: 1200px) {
		.edit {
			--field-height: 40px;

			padding-block: 8px;
		}

		.message p {
			margin-bottom: 2px;
		}
	}
</style>
