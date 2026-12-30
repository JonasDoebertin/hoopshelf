<script lang="ts" module>
	export type { ActionMenuItem } from './action-menu.js';
</script>

<script lang="ts">
	import { tick, type Snippet } from 'svelte';
	import { createAttachmentKey } from 'svelte/attachments';
	import type { HTMLButtonAttributes } from 'svelte/elements';
	import Check from '@lucide/svelte/icons/check';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { ActionMenuItem } from './action-menu.js';
	import IconButton from './IconButton.svelte';

	type Props = {
		items: ActionMenuItem[];
		label?: string;
		triggerVariant?: 'outlined' | 'plain';
		/**
		 * The side of the trigger the menu lines up with. `start` switches to the end when it would
		 * leave the window, `auto` the other way around.
		 */
		align?: 'start' | 'end' | 'auto';
		/** In pixels. */
		width?: number;
		/** A menu that picks values marks the picked ones: one of them, or any number. */
		selection?: 'single' | 'multiple';
		/** Draws its own trigger: spread `props` on a button. */
		trigger?: Snippet<[{ props: HTMLButtonAttributes; open: boolean }]>;
		/** Drawn above the items, for example a field that narrows them down. It takes the focus. */
		header?: Snippet;
		/** Drawn below the items. */
		footer?: Snippet;
		onclose?: () => void;
	};

	let {
		items,
		label,
		triggerVariant = 'plain',
		align = 'end',
		width = 240,
		selection,
		trigger: customTrigger,
		header,
		footer,
		onclose
	}: Props = $props();

	const WINDOW_MARGIN = 8;

	const id = $props.id();
	let open = $state(false);
	let placement = $state<'start' | 'end'>('end');
	let root = $state<HTMLElement>();
	let trigger = $state<HTMLButtonElement>();
	let headerElement = $state<HTMLElement>();
	let itemElements = $state<HTMLElement[]>([]);

	const accessibleLabel = $derived(label ?? t('actionMenu.label'));
	const itemRole = $derived(
		{ single: 'menuitemradio', multiple: 'menuitemcheckbox', none: 'menuitem' }[selection ?? 'none']
	);

	/** Keeps the asked side unless the menu would leave the window there and fits on the other. */
	function placementFor(): 'start' | 'end' {
		if (align === 'end' || !trigger) return 'end';
		const { left, right } = trigger.getBoundingClientRect();
		const endFits = right - width >= WINDOW_MARGIN;
		if (align === 'auto') return endFits ? 'end' : 'start';
		const startFits = left + width <= innerWidth - WINDOW_MARGIN;
		return startFits || !endFits ? 'start' : 'end';
	}

	function headerField(): HTMLElement | null {
		return headerElement?.querySelector<HTMLElement>('input, button') ?? null;
	}

	async function openAt(index: number) {
		placement = placementFor();
		open = true;
		await tick();
		const field = headerField();
		if (field) field.focus();
		else focusItem(index);
	}

	function close({ restoreFocus }: { restoreFocus: boolean }) {
		open = false;
		if (restoreFocus) trigger?.focus();
		onclose?.();
	}

	function focusItem(index: number) {
		const count = items.length;
		itemElements[(index + count) % count]?.focus();
	}

	function focusedIndex(): number {
		return itemElements.findIndex((element) => element === document.activeElement);
	}

	/** A menu that picks any number of values stays open, so she can pick several. */
	function select(item: ActionMenuItem) {
		if (selection !== 'multiple') close({ restoreFocus: true });
		item.onselect?.();
	}

	function onHeaderKeydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown') {
			event.preventDefault();
			focusItem(0);
		} else if (event.key === 'Escape') {
			event.preventDefault();
			close({ restoreFocus: true });
		} else if (event.key === 'Tab') {
			close({ restoreFocus: false });
		}
	}

	/** Above the first item lies the field of the header, when there is one. */
	function focusAbove() {
		const index = focusedIndex();
		const field = headerField();
		if (index === 0 && field) field.focus();
		else focusItem(index - 1);
	}

	function onTriggerClick() {
		if (open) close({ restoreFocus: false });
		else void openAt(0);
	}

	function onTriggerKeydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
			event.preventDefault();
			void openAt(event.key === 'ArrowDown' ? 0 : items.length - 1);
		}
	}

	function onMenuKeydown(event: KeyboardEvent) {
		const moves: Record<string, () => void> = {
			ArrowDown: () => focusItem(focusedIndex() + 1),
			ArrowUp: focusAbove,
			Home: () => focusItem(0),
			End: () => focusItem(items.length - 1),
			Escape: () => close({ restoreFocus: true })
		};
		if (event.key === 'Tab') {
			close({ restoreFocus: false });
		} else if (event.key in moves) {
			event.preventDefault();
			moves[event.key]();
		}
	}

	const triggerProps = $derived({
		'aria-haspopup': 'menu',
		'aria-expanded': open ? 'true' : 'false',
		'aria-controls': open ? `${id}-menu` : undefined,
		onclick: onTriggerClick,
		onkeydown: onTriggerKeydown,
		[createAttachmentKey()]: (element: HTMLButtonElement) => {
			trigger = element;
		}
	} satisfies HTMLButtonAttributes);

	function onWindowPointerdown(event: PointerEvent) {
		if (open && !root?.contains(event.target as Node)) close({ restoreFocus: false });
	}
</script>

<svelte:window onpointerdown={onWindowPointerdown} />

<div class="action-menu" bind:this={root}>
	{#if customTrigger}
		{@render customTrigger({ props: triggerProps, open })}
	{:else}
		<IconButton
			bind:element={trigger}
			icon={Ellipsis}
			label={accessibleLabel}
			variant={triggerVariant}
			aria-haspopup="menu"
			aria-expanded={open ? 'true' : 'false'}
			aria-controls={open ? `${id}-menu` : undefined}
			onclick={onTriggerClick}
			onkeydown={onTriggerKeydown}
		/>
	{/if}
	{#if open}
		<div class="popover {placement}" style:width="{width}px">
			{#if header}
				<div
					class="header"
					bind:this={headerElement}
					onkeydown={onHeaderKeydown}
					role="presentation"
				>
					{@render header()}
				</div>
			{/if}
			<div
				class="menu"
				id="{id}-menu"
				role="menu"
				tabindex="-1"
				aria-label={accessibleLabel}
				onkeydown={onMenuKeydown}
			>
				{#each items as item, index (index)}
					{#snippet content()}
						{#if item.icon}
							<item.icon class={['icon', item.iconTone]} size={18} aria-hidden="true" />
						{/if}
						<span class="label" title={item.detail && item.label}>{item.label}</span>
						{#if item.detail}<span class="detail">{item.detail}</span>{/if}
						{#if item.checked}
							<Check class="check" size={18} aria-hidden="true" />
						{/if}
					{/snippet}
					{#if item.separated}
						<div class="divider" role="separator"></div>
					{/if}
					{#if item.href}
						<!-- eslint-disable svelte/no-navigation-without-resolve -- file links point at the API, not at a route -->
						<a
							bind:this={itemElements[index]}
							class="item"
							class:danger={item.tone === 'danger'}
							role="menuitem"
							tabindex="-1"
							href={item.href}
							target={item.newTab ? '_blank' : undefined}
							rel={item.newTab ? 'noopener' : undefined}
							download={item.newTab ? undefined : ''}
							onclick={() => select(item)}
						>
							{@render content()}
						</a>
						<!-- eslint-enable svelte/no-navigation-without-resolve -->
					{:else}
						<button
							bind:this={itemElements[index]}
							type="button"
							class="item"
							class:danger={item.tone === 'danger'}
							role={itemRole}
							aria-checked={selection ? (item.checked ?? false) : undefined}
							tabindex="-1"
							onclick={() => select(item)}
						>
							{@render content()}
						</button>
					{/if}
				{/each}
			</div>
			{#if footer}
				<div class="footer" role="status">{@render footer()}</div>
			{/if}
		</div>
	{/if}
</div>

<style>
	.action-menu {
		position: relative;
		display: inline-flex;
	}

	.popover {
		position: absolute;
		top: calc(100% + 4px);
		z-index: 20;
		display: flex;
		flex-direction: column;
		max-width: calc(100vw - 16px);
		max-height: min(420px, 60dvh);
		border: 1px solid var(--border);
		border-radius: var(--radius-md);
		background: var(--surface);
		box-shadow: var(--shadow-lg);
	}

	.popover.end {
		right: 0;
	}

	.popover.start {
		left: 0;
	}

	.header {
		padding: 8px 8px 2px;
	}

	.menu {
		display: flex;
		flex-direction: column;
		min-height: 0;
		padding: 6px;
		overflow-y: auto;
	}

	.footer {
		padding: 0 16px 12px;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.item {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		gap: 10px;
		height: 44px;
		padding: 0 10px;
		border: 0;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--text);
		font: 400 15px/1.3 var(--font-body);
		text-align: left;
		text-decoration: none;
		cursor: pointer;
	}

	.item :global(.icon) {
		flex-shrink: 0;
		color: var(--text-muted);
	}

	.item :global(.icon.danger) {
		color: var(--danger);
	}

	.divider {
		flex-shrink: 0;
		height: 1px;
		margin: 4px 0;
		background: var(--border);
	}

	.label {
		flex: 1;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.detail {
		flex-shrink: 0;
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.item :global(.check) {
		flex-shrink: 0;
		color: var(--accent);
	}

	.item:hover,
	.item:focus-visible {
		background: var(--surface-sunken);
		outline: none;
	}

	.item.danger,
	.item.danger :global(.icon) {
		color: var(--danger);
	}
</style>
