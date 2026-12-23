<script lang="ts">
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import CircleX from '@lucide/svelte/icons/circle-x';

	type Props = {
		text: string;
		tone?: 'default' | 'danger';
		actionLabel?: string;
		onaction?: () => void;
	};

	let { text, tone = 'default', actionLabel, onaction }: Props = $props();

	const Icon = $derived(tone === 'danger' ? CircleX : CircleCheck);
</script>

<div class="toast {tone}">
	<Icon class="icon" size={18} aria-hidden="true" />
	<p class="text">{text}</p>
	{#if actionLabel && onaction}
		<button type="button" class="action touch-target" onclick={onaction}>{actionLabel}</button>
	{/if}
</div>

<style>
	.toast {
		display: inline-flex;
		align-items: center;
		gap: 12px;
		max-width: 100%;
		padding: 12px 16px;
		border-radius: var(--radius-md);
		background: var(--text);
		box-shadow: var(--shadow-lg);
		color: var(--toast-highlight);
	}

	.toast.danger {
		color: var(--toast-danger);
	}

	.toast :global(.icon) {
		flex-shrink: 0;
	}

	.text {
		margin: 0;
		color: var(--text-inverse);
		font: 400 14px/1.4 var(--font-body);
	}

	.action {
		flex-shrink: 0;
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--toast-highlight);
		font: 700 14px/1.4 var(--font-body);
		cursor: pointer;
	}

	.action:hover {
		text-decoration: underline;
	}

	.action:focus-visible {
		outline: 2px solid currentColor;
		outline-offset: 2px;
		border-radius: 2px;
	}
</style>
