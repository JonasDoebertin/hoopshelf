<script lang="ts">
	import type { HTMLInputAttributes } from 'svelte/elements';
	import Eye from '@lucide/svelte/icons/eye';
	import EyeOff from '@lucide/svelte/icons/eye-off';
	import Lock from '@lucide/svelte/icons/lock';
	import Search from '@lucide/svelte/icons/search';
	import X from '@lucide/svelte/icons/x';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = Omit<HTMLInputAttributes, 'type' | 'value' | 'id' | 'readonly'> & {
		label: string;
		kind?: 'text' | 'search' | 'password';
		value?: string;
		hint?: string;
		error?: string;
		/** Marks the value as wrong where the message stands outside the field. */
		invalid?: boolean;
		/** The id of a message outside the field. */
		describedBy?: string;
		locked?: boolean;
		/** Draws a search field like the other fields, for a white background. */
		outlined?: boolean;
		/** Sets the value in the mono font, as for URLs. */
		monospace?: boolean;
		/** Keeps the label for assistive technology only, where the context already names the field. */
		labelHidden?: boolean;
		/** Fixed text behind the value, such as the extension of a file name. */
		suffix?: string;
		element?: HTMLInputElement;
		/** Offers a button that empties a search field. */
		onclear?: () => void;
	};

	let {
		label,
		kind = 'text',
		value = $bindable(''),
		hint,
		error,
		invalid = false,
		describedBy,
		locked = false,
		outlined = false,
		monospace = false,
		labelHidden = false,
		suffix,
		element = $bindable(),
		onclear,
		...rest
	}: Props = $props();

	const id = $props.id();
	let revealed = $state(false);

	const isInvalid = $derived(invalid || Boolean(error));
	const description = $derived(error || hint);
	const describedByIds = $derived(
		[suffix && `${id}-suffix`, description ? `${id}-description` : describedBy]
			.filter(Boolean)
			.join(' ') || undefined
	);
	const showsRevealButton = $derived(kind === 'password' && !locked);
	const inputType = $derived.by(() => {
		if (locked) return 'text';
		if (kind === 'password') return revealed ? 'text' : 'password';
		return kind;
	});
</script>

<div class="field">
	<label class="label" class:visually-hidden={kind === 'search' || labelHidden} for="{id}-input">
		{label}
	</label>
	<div
		class="box"
		class:sunken={kind === 'search' && !outlined}
		class:locked
		class:invalid={isInvalid}
	>
		{#if kind === 'search'}
			<Search class="leading" size={18} aria-hidden="true" />
		{/if}
		<input
			{...rest}
			bind:this={element}
			id="{id}-input"
			type={inputType}
			bind:value
			class:monospace
			readonly={locked}
			aria-invalid={isInvalid ? 'true' : undefined}
			aria-describedby={describedByIds}
		/>
		{#if suffix}
			<span class="suffix" id="{id}-suffix">{suffix}</span>
		{/if}
		{#if showsRevealButton}
			<button
				type="button"
				class="reveal touch-target"
				aria-label={revealed ? t('field.hidePassword') : t('field.showPassword')}
				onclick={() => (revealed = !revealed)}
			>
				{#if revealed}
					<EyeOff size={18} aria-hidden="true" />
				{:else}
					<Eye size={18} aria-hidden="true" />
				{/if}
			</button>
		{:else if kind === 'search' && onclear && value}
			<button
				type="button"
				class="reveal touch-target"
				aria-label={t('search.clear')}
				onclick={() => {
					onclear();
					element?.focus();
				}}
			>
				<X size={18} aria-hidden="true" />
			</button>
		{:else if locked}
			<Lock class="trailing" size={18} aria-hidden="true" />
		{/if}
	</div>
	{#if description}
		<p class="description" class:invalid={isInvalid} id="{id}-description">{description}</p>
	{/if}
</div>

<style>
	.field {
		display: flex;
		flex-direction: column;
		gap: 6px;
		width: 100%;
	}

	.label {
		color: var(--text);
		font: 600 14px/1.4 var(--font-body);
	}

	.box {
		display: flex;
		align-items: center;
		gap: 8px;
		height: var(--field-height, 44px);
		padding: 0 12px 0 14px;
		border: 1px solid var(--border-input);
		border-radius: 10px;
		background: var(--surface);
		color: var(--text-muted);
	}

	.box:focus-within {
		border-color: var(--accent);
		box-shadow: inset 0 0 0 1px var(--accent);
	}

	.box.sunken {
		border-color: transparent;
		background: var(--surface-sunken);
	}

	.box.locked {
		background: var(--surface-sunken);
	}

	.box.invalid {
		border-color: var(--danger);
	}

	.box.invalid:focus-within {
		box-shadow: inset 0 0 0 1px var(--danger);
	}

	/* The field reaches over the border of its box, so the whole box takes a tap. */
	input {
		flex: 1;
		min-width: 0;
		height: calc(100% + 2px);
		margin-block: -1px;
		padding: 0;
		border: 0;
		outline: none;
		background: transparent;
		color: var(--text);
		font: 400 16px/1.4 var(--font-body);
	}

	input.monospace {
		font: 400 16px/1.4 var(--font-mono);
	}

	input::placeholder,
	.locked input {
		color: var(--text-muted);
	}

	input::-webkit-search-cancel-button {
		appearance: none;
	}

	.box :global(.leading),
	.box :global(.trailing) {
		flex-shrink: 0;
	}

	.suffix {
		flex-shrink: 0;
		font: 400 16px/1.4 var(--font-body);
	}

	.reveal {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 42px;
		height: calc(var(--field-height, 44px) - 2px);
		margin-right: -12px;
		padding: 0;
		border: 0;
		border-radius: 0 9px 9px 0;
		background: transparent;
		color: var(--text-muted);
		cursor: pointer;
	}

	.reveal:hover {
		color: var(--text);
	}

	.reveal:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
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
