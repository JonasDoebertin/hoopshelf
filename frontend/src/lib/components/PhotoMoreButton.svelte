<script lang="ts">
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import type { HTMLButtonAttributes } from 'svelte/elements';

	type Props = Omit<HTMLButtonAttributes, 'children' | 'class' | 'type'> & {
		label: string;
		/** Its menu is shown. */
		open?: boolean;
		/** An action of the photo is being stored: the button keeps the focus but does nothing. */
		busy?: boolean;
	};

	let { label, open = false, busy = false, onclick, onkeydown, ...rest }: Props = $props();
</script>

<button
	{...rest}
	type="button"
	class={['photo-more-button', { open, busy }]}
	aria-label={label}
	aria-disabled={busy ? 'true' : undefined}
	title={label}
	onclick={busy ? undefined : onclick}
	onkeydown={busy ? undefined : onkeydown}
>
	<span class="face"><Ellipsis size={18} aria-hidden="true" /></span>
</button>

<style>
	.photo-more-button {
		display: flex;
		align-items: flex-end;
		justify-content: flex-end;
		width: 44px;
		height: 44px;
		padding: 6px;
		border: 0;
		background: transparent;
		color: var(--text);
		cursor: pointer;
	}

	.face {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 32px;
		height: 32px;
		border: 1px solid var(--border-input);
		border-radius: 8px;
		background: var(--surface);
	}

	.photo-more-button:hover:not(.busy) .face {
		background: var(--surface-sunken);
	}

	.photo-more-button:focus-visible {
		outline: none;
	}

	.photo-more-button:focus-visible .face {
		outline: 2px solid var(--accent);
		outline-offset: -1px;
	}

	.open .face,
	.photo-more-button.open:hover .face {
		border-color: var(--accent);
		background: var(--accent-soft);
		color: var(--accent-ink);
	}

	.busy {
		cursor: progress;
		opacity: 0.5;
	}
</style>
