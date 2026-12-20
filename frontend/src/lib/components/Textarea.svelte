<script lang="ts">
	import type { HTMLTextareaAttributes } from 'svelte/elements';

	type Props = Omit<HTMLTextareaAttributes, 'value' | 'id'> & {
		label: string;
		value?: string;
		hint?: string;
		error?: string;
		monospace?: boolean;
	};

	let { label, value = $bindable(''), hint, error, monospace = false, ...rest }: Props = $props();

	const id = $props.id();
	const invalid = $derived(Boolean(error));
	const description = $derived(error || hint);
</script>

<div class="textarea">
	<label class="label" for="{id}-input">{label}</label>
	<textarea
		{...rest}
		id="{id}-input"
		class:monospace
		class:invalid
		bind:value
		spellcheck={monospace ? false : rest.spellcheck}
		aria-invalid={invalid ? 'true' : undefined}
		aria-describedby={description ? `${id}-description` : undefined}></textarea>
	{#if description}
		<p class="description" class:invalid id="{id}-description">{description}</p>
	{/if}
</div>

<style>
	.textarea {
		display: flex;
		flex-direction: column;
		gap: 6px;
		width: 100%;
	}

	.label {
		color: var(--text);
		font: 600 14px/1.4 var(--font-body);
	}

	textarea {
		min-height: 104px;
		padding: 10px 14px;
		border: 1px solid var(--border-strong);
		border-radius: 10px;
		outline: none;
		background: var(--surface);
		color: var(--text);
		font: 400 15px/1.45 var(--font-body);
		resize: vertical;
	}

	textarea::placeholder {
		color: var(--text-muted);
	}

	textarea:focus {
		border-color: var(--accent);
		box-shadow: inset 0 0 0 1px var(--accent);
	}

	textarea.monospace {
		background: var(--surface-sunken);
		font: 400 13px/1.45 var(--font-mono);
	}

	textarea.invalid {
		border-color: var(--danger);
	}

	.description {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.description.invalid {
		color: var(--danger);
	}
</style>
