<script lang="ts">
	import Toast from '#lib/components/Toast.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';

	function releaseWhenFocusLeaves(event: FocusEvent & { currentTarget: HTMLElement }) {
		if (!event.currentTarget.contains(event.relatedTarget as Node | null)) toasts.release('focus');
	}
</script>

<section
	class="toast-region"
	aria-label={t('toast.region')}
	aria-live="polite"
	role="status"
	onpointerenter={() => toasts.hold('hover')}
	onpointerleave={() => toasts.release('hover')}
	onfocusin={() => toasts.hold('focus')}
	onfocusout={releaseWhenFocusLeaves}
>
	{#each toasts.items as toast (toast.id)}
		<Toast
			text={toast.text}
			tone={toast.tone}
			actionLabel={toast.action?.label}
			onaction={toast.action &&
				(() => {
					toast.action?.run();
					toasts.dismiss(toast.id);
				})}
		/>
	{/each}
</section>

<style>
	.toast-region {
		position: fixed;
		bottom: calc(24px + max(var(--bottom-bar-height, 0px), env(safe-area-inset-bottom)));
		left: 50%;
		z-index: 50;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 8px;
		width: max-content;
		max-width: calc(100vw - 32px);
		transform: translateX(-50%);
		pointer-events: none;
	}

	@media (max-width: 639px) {
		.toast-region {
			bottom: max(
				calc(96px + env(safe-area-inset-bottom)),
				calc(12px + var(--bottom-bar-height, 0px))
			);
		}
	}

	.toast-region > :global(*) {
		pointer-events: auto;
	}
</style>
