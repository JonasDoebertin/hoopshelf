<script lang="ts" module>
	export type { ActionMenuItem } from './action-menu.js';
</script>

<script lang="ts">
	import { tick, type Snippet } from 'svelte';
	import { createAttachmentKey } from 'svelte/attachments';
	import type { HTMLButtonAttributes } from 'svelte/elements';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { ActionMenuItem } from './action-menu.js';
	import IconButton from './IconButton.svelte';

	type Props = {
		items: ActionMenuItem[];
		label?: string;
		triggerVariant?: 'outlined' | 'plain';
		align?: 'start' | 'end';
		/** Draws its own trigger: spread `props` on a button. */
		trigger?: Snippet<[{ props: HTMLButtonAttributes; open: boolean }]>;
	};

	let {
		items,
		label,
		triggerVariant = 'plain',
		align = 'end',
		trigger: customTrigger
	}: Props = $props();

	const id = $props.id();
	let open = $state(false);
	let root = $state<HTMLElement>();
	let trigger = $state<HTMLButtonElement>();
	let itemElements = $state<HTMLElement[]>([]);

	const accessibleLabel = $derived(label ?? t('actionMenu.label'));

	async function openAt(index: number) {
		open = true;
		await tick();
		focusItem(index);
	}

	function close({ restoreFocus }: { restoreFocus: boolean }) {
		open = false;
		if (restoreFocus) trigger?.focus();
	}

	function focusItem(index: number) {
		const count = items.length;
		itemElements[(index + count) % count]?.focus();
	}

	function focusedIndex(): number {
		return itemElements.findIndex((element) => element === document.activeElement);
	}

	function select(item: ActionMenuItem) {
		close({ restoreFocus: true });
		item.onselect?.();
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
			ArrowUp: () => focusItem(focusedIndex() - 1),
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
		<div
			class="menu {align}"
			id="{id}-menu"
			role="menu"
			tabindex="-1"
			aria-label={accessibleLabel}
			onkeydown={onMenuKeydown}
		>
			{#each items as item, index (index)}
				{#snippet content()}
					{#if item.icon}
						<item.icon class="icon" size={18} aria-hidden="true" />
					{/if}
					{item.label}
				{/snippet}
				{#if item.href}
					<!-- eslint-disable svelte/no-navigation-without-resolve -- download links point at the API, not at a route -->
					<a
						bind:this={itemElements[index]}
						class="item"
						class:danger={item.tone === 'danger'}
						role="menuitem"
						tabindex="-1"
						href={item.href}
						download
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
						role="menuitem"
						tabindex="-1"
						onclick={() => select(item)}
					>
						{@render content()}
					</button>
				{/if}
			{/each}
		</div>
	{/if}
</div>

<style>
	.action-menu {
		position: relative;
		display: inline-flex;
	}

	.menu {
		position: absolute;
		top: calc(100% + 4px);
		z-index: 20;
		display: flex;
		flex-direction: column;
		width: 240px;
		padding: 6px;
		border: 1px solid var(--border);
		border-radius: var(--radius-md);
		background: var(--surface);
		box-shadow: var(--shadow-lg);
	}

	.menu.end {
		right: 0;
	}

	.menu.start {
		left: 0;
	}

	.item {
		display: flex;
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
