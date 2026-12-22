<script lang="ts">
	import { t } from '#lib/i18n/index.svelte.js';
	import TagChip from './TagChip.svelte';

	type Props = {
		label: string;
		tags: string[];
		suggestions?: string[];
		placeholder?: string;
		maxlength?: number;
		onchange: (tags: string[]) => void;
		onquery?: (text: string) => void;
		/** The text field, for the page to put focus on. */
		element?: HTMLInputElement;
	};

	let {
		label,
		tags,
		suggestions = [],
		placeholder,
		maxlength,
		onchange,
		onquery,
		element = $bindable()
	}: Props = $props();

	const id = $props.id();
	let text = $state('');

	const has = (tag: string) =>
		tags.some((existing) => existing.toLowerCase() === tag.toLowerCase());
	const offered = $derived(suggestions.filter((suggestion) => !has(suggestion)));

	function setText(value: string) {
		text = value;
		onquery?.(value);
	}

	function add(tag: string) {
		const name = tag.trim();
		setText('');
		if (name && !has(name)) onchange([...tags, name]);
	}

	function remove(index: number) {
		onchange(tags.filter((_, position) => position !== index));
		element?.focus();
	}

	function onkeydown(event: KeyboardEvent) {
		if (event.key === 'Enter' || event.key === ',') {
			if (!text.trim() && event.key === 'Enter') return;
			event.preventDefault();
			add(text);
		} else if (event.key === 'Backspace' && text === '' && tags.length > 0) {
			event.preventDefault();
			onchange(tags.slice(0, -1));
		}
	}

	function oninput(event: Event & { currentTarget: HTMLInputElement }) {
		const value = event.currentTarget.value;
		if (value.includes(',')) {
			const parts = value.split(',');
			const rest = parts.pop() ?? '';
			const added = parts.map((part) => part.trim()).filter((part) => part && !has(part));
			if (added.length > 0) onchange([...tags, ...new Set(added)]);
			setText(rest);
		} else {
			setText(value);
		}
	}
</script>

<div class="tag-input">
	<label class="label" for="{id}-input">{label}</label>
	<div class="box">
		{#each tags as tag, index (tag)}
			<TagChip label={tag} onremove={() => remove(index)} />
		{/each}
		<input
			bind:this={element}
			id="{id}-input"
			type="text"
			autocomplete="off"
			enterkeyhint="done"
			value={text}
			{placeholder}
			{maxlength}
			{oninput}
			{onkeydown}
			onblur={() => add(text)}
		/>
	</div>
	{#if offered.length > 0}
		<div class="suggestions" role="group" aria-label={t('tagInput.existing')}>
			<span class="suggest-label" aria-hidden="true">{t('tagInput.existing')}</span>
			{#each offered as suggestion (suggestion)}
				<button
					type="button"
					class="suggestion touch-target"
					onpointerdown={(event) => event.preventDefault()}
					onclick={() => add(suggestion)}
				>
					{t('tagInput.add', { tag: suggestion })}
				</button>
			{/each}
		</div>
	{/if}
</div>

<style>
	.tag-input {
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
		flex-wrap: wrap;
		align-items: center;
		gap: 6px;
		min-height: 44px;
		padding: 6px 8px;
		border: 1px solid var(--border-strong);
		border-radius: 10px;
		background: var(--surface);
		cursor: text;
	}

	.box:focus-within {
		border-color: var(--accent);
		box-shadow: inset 0 0 0 1px var(--accent);
	}

	/* The field reaches over the padding and border of its box, so the whole row takes a tap. */
	input {
		flex: 1;
		min-width: 120px;
		height: 44px;
		margin-block: -7px;
		padding: 0 4px;
		border: 0;
		outline: none;
		background: transparent;
		color: var(--text);
		font: 400 16px/1.4 var(--font-body);
	}

	input::placeholder {
		color: var(--text-muted);
	}

	.suggestions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px;
	}

	.suggest-label {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.suggestion {
		padding: 4px 10px;
		border: 0;
		border-radius: var(--radius-pill);
		background: var(--surface-sunken);
		color: var(--text-muted);
		font: 600 13px/1.3 var(--font-body);
		cursor: pointer;
	}

	.suggestion:hover {
		color: var(--text);
	}

	.suggestion:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
</style>
