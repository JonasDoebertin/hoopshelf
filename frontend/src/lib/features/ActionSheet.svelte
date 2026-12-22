<script lang="ts">
	import BottomSheet from '#lib/components/BottomSheet.svelte';
	import type { ActionMenuItem } from '#lib/components/action-menu.js';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		title: string;
		text?: string;
		/** A file name as the title, set in the monospace font. */
		fileTitle?: boolean;
		actions: ActionMenuItem[];
		/** Marks the first action as the one she most likely wants. */
		suggestFirst?: boolean;
		onclose: () => void;
	};

	let { title, text, fileTitle = false, actions, suggestFirst = false, onclose }: Props = $props();

	let open = $state(true);

	function select(action: ActionMenuItem, event: MouseEvent) {
		open = false;
		onclose();
		action.onselect?.(event);
	}
</script>

<BottomSheet
	bind:open
	{title}
	{text}
	{fileTitle}
	cancelLabel={t('common.cancel')}
	oncancel={onclose}
>
	<ul class="actions">
		{#each actions as action, index (action.label)}
			<li>
				{#if action.href}
					<!-- eslint-disable svelte/no-navigation-without-resolve -- download links point at the API, not at a route -->
					<a
						class="action"
						class:danger={action.tone === 'danger'}
						href={action.href}
						download
						onclick={(event) => select(action, event)}
					>
						{#if action.icon}<action.icon class="icon" size={20} aria-hidden="true" />{/if}
						{action.label}
					</a>
					<!-- eslint-enable svelte/no-navigation-without-resolve -->
				{:else}
					<button
						type="button"
						class="action"
						class:suggested={suggestFirst && index === 0}
						class:danger={action.tone === 'danger'}
						onclick={(event) => select(action, event)}
					>
						{#if action.icon}<action.icon class="icon" size={20} aria-hidden="true" />{/if}
						{action.label}
					</button>
				{/if}
			</li>
		{/each}
	</ul>
</BottomSheet>

<style>
	.actions {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.action {
		display: flex;
		align-items: center;
		gap: 12px;
		width: 100%;
		height: 52px;
		padding: 0 10px;
		border: 0;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--text);
		font: 400 16px/1.3 var(--font-body);
		text-align: left;
		text-decoration: none;
		cursor: pointer;
	}

	.action :global(.icon) {
		flex-shrink: 0;
		color: var(--text-muted);
	}

	.action:hover,
	.action.suggested {
		background: var(--accent-soft);
	}

	.action:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}

	.action.danger,
	.action.danger :global(.icon) {
		color: var(--danger);
	}
</style>
