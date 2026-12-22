<script lang="ts" module>
	export type ComboboxOption = { id: number; name: string };
</script>

<script lang="ts">
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import Plus from '@lucide/svelte/icons/plus';

	type Props = {
		label: string;
		value: ComboboxOption | null;
		options: ComboboxOption[];
		hint?: string;
		placeholder?: string;
		createLabel?: (name: string) => string;
		/** Offered first, before she types, to take the choice away again. */
		noneLabel?: string;
		onselect: (option: ComboboxOption) => void;
		oncreate?: (name: string) => void;
		onclear?: () => void;
		/** The text field, for the page to put focus on. */
		element?: HTMLInputElement;
	};

	let {
		label,
		value,
		options,
		hint,
		placeholder,
		createLabel,
		noneLabel,
		onselect,
		oncreate,
		onclear,
		element = $bindable()
	}: Props = $props();

	type Item =
		| { kind: 'none' }
		| { kind: 'create'; name: string }
		| { kind: 'option'; option: ComboboxOption };

	const id = $props.id();
	let open = $state(false);
	let query = $state<string | null>(null);
	let active = $state(0);

	const typed = $derived(query?.trim() ?? '');
	const matches = $derived(
		typed
			? options.filter((option) => option.name.toLowerCase().includes(typed.toLowerCase()))
			: options
	);
	const canCreate = $derived(
		Boolean(oncreate && createLabel && typed) &&
			!options.some((option) => option.name.toLowerCase() === typed.toLowerCase())
	);
	const canClear = $derived(Boolean(noneLabel && onclear) && !typed);
	const items = $derived<Item[]>([
		...(canClear ? [{ kind: 'none' as const }] : []),
		...matches.map((option) => ({ kind: 'option' as const, option })),
		...(canCreate ? [{ kind: 'create' as const, name: typed }] : [])
	]);
	const activeItem = $derived(open ? items[active] : undefined);

	function show() {
		open = true;
		active = 0;
	}

	function close() {
		open = false;
		query = null;
	}

	function choose(item: Item) {
		close();
		if (item.kind === 'create') oncreate?.(item.name);
		else if (item.kind === 'none') {
			if (value !== null) onclear?.();
		} else if (item.option.id !== value?.id) onselect(item.option);
	}

	function move(step: number) {
		if (!open) {
			show();
			return;
		}
		if (items.length > 0) active = (active + step + items.length) % items.length;
	}

	function onkeydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
			event.preventDefault();
			move(event.key === 'ArrowDown' ? 1 : -1);
		} else if (event.key === 'Enter' && activeItem) {
			event.preventDefault();
			choose(activeItem);
		} else if (event.key === 'Escape' && open) {
			event.preventDefault();
			close();
		}
	}

	function oninput(event: Event & { currentTarget: HTMLInputElement }) {
		query = event.currentTarget.value;
		show();
	}

	function optionId(index: number): string {
		return `${id}-option-${index}`;
	}
</script>

<div class="combobox">
	<label class="label" for="{id}-input">{label}</label>
	<div class="anchor">
		<div class="box" class:open>
			<input
				bind:this={element}
				id="{id}-input"
				type="text"
				role="combobox"
				autocomplete="off"
				aria-autocomplete="list"
				aria-expanded={open ? 'true' : 'false'}
				aria-controls="{id}-listbox"
				aria-activedescendant={activeItem ? optionId(active) : undefined}
				aria-describedby={hint ? `${id}-hint` : undefined}
				value={query ?? value?.name ?? ''}
				{placeholder}
				{oninput}
				{onkeydown}
				onclick={() => (open ? undefined : show())}
				onblur={close}
			/>
			<button
				type="button"
				class="toggle"
				tabindex="-1"
				aria-hidden="true"
				onpointerdown={(event) => event.preventDefault()}
				onclick={() => {
					if (open) close();
					else show();
					element?.focus();
				}}
			>
				<ChevronDown size={18} />
			</button>
		</div>
		<ul class="menu" id="{id}-listbox" role="listbox" aria-label={label} hidden={!open}>
			{#each items as item, index (item.kind === 'option' ? item.option.id : item.kind)}
				<!-- svelte-ignore a11y_click_events_have_key_events -->
				<li
					id={optionId(index)}
					class="option"
					class:create={item.kind === 'create'}
					class:none={item.kind === 'none'}
					class:active={index === active}
					role="option"
					aria-selected={index === active ? 'true' : 'false'}
					onpointerdown={(event) => event.preventDefault()}
					onpointerenter={() => (active = index)}
					onclick={() => choose(item)}
				>
					{#if item.kind === 'create'}
						<Plus size={16} aria-hidden="true" />
						{createLabel?.(item.name)}
					{:else if item.kind === 'none'}
						{noneLabel}
					{:else}
						{item.option.name}
					{/if}
				</li>
			{/each}
		</ul>
	</div>
	{#if hint}
		<p class="hint" id="{id}-hint">{hint}</p>
	{/if}
</div>

<style>
	.combobox {
		display: flex;
		flex-direction: column;
		gap: 6px;
		width: 100%;
	}

	.label {
		color: var(--text);
		font: 600 14px/1.4 var(--font-body);
	}

	.anchor {
		position: relative;
	}

	.box {
		display: flex;
		align-items: center;
		height: 44px;
		padding: 0 0 0 14px;
		border: 1px solid var(--border-strong);
		border-radius: 10px;
		background: var(--surface);
	}

	.box:focus-within,
	.box.open {
		border-color: var(--accent);
		box-shadow: inset 0 0 0 1px var(--accent);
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

	input::placeholder {
		color: var(--text-muted);
	}

	.toggle {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 44px;
		height: 42px;
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--text);
		cursor: pointer;
	}

	.menu {
		position: absolute;
		top: calc(100% + 6px);
		right: 0;
		left: 0;
		z-index: 20;
		display: flex;
		flex-direction: column;
		max-height: 280px;
		margin: 0;
		padding: 6px;
		overflow-y: auto;
		border: 1px solid var(--border);
		border-radius: var(--radius-md);
		background: var(--surface);
		box-shadow: var(--shadow-lg);
		list-style: none;
	}

	.menu[hidden] {
		display: none;
	}

	.option {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		gap: 8px;
		min-height: 40px;
		padding: 0 10px;
		border-radius: var(--radius-sm);
		color: var(--text);
		font: 400 15px/1.3 var(--font-body);
		cursor: pointer;
	}

	@media (max-width: 1199px) {
		.option {
			min-height: 44px;
		}
	}

	.option.active {
		background: var(--surface-sunken);
	}

	.option.none {
		color: var(--text-muted);
	}

	.option.create {
		background: var(--accent-soft);
		color: var(--accent-ink);
		font-weight: 600;
	}

	.option.create.active {
		background: color-mix(in srgb, var(--accent-soft) 85%, var(--accent));
	}

	.hint {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}
</style>
