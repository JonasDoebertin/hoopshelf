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

	function select(action: ActionMenuItem) {
		open = false;
		onclose();
		action.onselect?.();
	}
</script>

{#snippet label(action: ActionMenuItem)}
	<span class="label">{action.label}</span>
	{#if action.detail}<span class="detail">{action.detail}</span>{/if}
{/snippet}

<BottomSheet
	bind:open
	{title}
	{text}
	{fileTitle}
	cancelLabel={t('common.cancel')}
	oncancel={onclose}
>
	<ul class="actions">
		{#each actions as action, index (index)}
			{#if action.groupHeading}
				<li class="group-heading">{action.groupHeading}</li>
			{/if}
			<li class:separated={action.separated}>
				{#if action.href}
					<!-- eslint-disable svelte/no-navigation-without-resolve -- file links point at the API, not at a route -->
					<a
						class="action"
						class:danger={action.tone === 'danger'}
						href={action.href}
						target={action.newTab ? '_blank' : undefined}
						rel={action.newTab ? 'noopener' : undefined}
						download={action.newTab ? undefined : ''}
						onclick={() => select(action)}
					>
						{#if action.icon}<action.icon class="icon" size={20} aria-hidden="true" />{/if}
						{@render label(action)}
					</a>
					<!-- eslint-enable svelte/no-navigation-without-resolve -->
				{:else}
					<button
						type="button"
						class="action"
						class:suggested={suggestFirst && index === 0}
						class:danger={action.tone === 'danger'}
						onclick={() => select(action)}
					>
						{#if action.icon}<action.icon class="icon" size={20} aria-hidden="true" />{/if}
						{@render label(action)}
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

	.label {
		flex: 1;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.detail {
		flex-shrink: 0;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.group-heading {
		padding: 10px 10px 4px;
		color: var(--text-muted);
		font: 600 13px/1.3 var(--font-body);
	}

	.separated {
		border-top: 1px solid var(--border);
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
