<script lang="ts">
	import { modal } from '#lib/a11y/modal.js';
	import type { components } from '#lib/api/schema.js';
	import Button from '#lib/components/Button.svelte';
	import StitchPreview from '#lib/components/StitchPreview.svelte';
	import { t } from '#lib/i18n/index.svelte.js';

	type DesignOut = components['schemas']['DesignOut'];

	type Props = {
		fileName: string;
		currentDesignId: number | null;
		designs: DesignOut[];
		designName: (design: DesignOut) => string;
		onmove: (designId: number) => void;
		onclose: () => void;
	};

	let { fileName, currentDesignId, designs, designName, onmove, onclose }: Props = $props();

	const id = $props.id();

	function move(designId: number) {
		onmove(designId);
		onclose();
	}
</script>

<dialog class="move-file-dialog" aria-labelledby="{id}-title" {@attach modal(onclose)}>
	<div class="panel">
		<h2 class="title" id="{id}-title">{t('editor.move.title', { file: fileName })}</h2>
		<ul class="designs">
			{#each designs as design (design.id)}
				{@const current = design.id === currentDesignId}
				<li>
					<button
						type="button"
						class="design"
						disabled={current}
						data-initial-focus={current ? undefined : true}
						onclick={() => move(design.id)}
					>
						<StitchPreview src={design.thumb_url} size={40} variant="sunken" />
						<span class="text">
							<span class="name">{designName(design)}</span>
							{#if current}
								<span class="note">{t('editor.move.current')}</span>
							{/if}
						</span>
					</button>
				</li>
			{/each}
		</ul>
		<div class="actions">
			<Button type="secondary" onclick={onclose}>{t('common.cancel')}</Button>
		</div>
	</div>
</dialog>

<style>
	.move-file-dialog {
		width: 420px;
		max-width: calc(100vw - 32px);
		max-height: calc(100dvh - 32px);
		padding: 0;
		border: 0;
		border-radius: 20px;
		background: var(--surface);
		box-shadow: var(--shadow-lg);
		color: var(--text);
		overflow: auto;
	}

	.move-file-dialog::backdrop {
		background: color-mix(in srgb, var(--text) 45%, transparent);
	}

	.panel {
		display: flex;
		flex-direction: column;
		gap: 12px;
		padding: 20px;
	}

	.title {
		margin: 0;
		overflow-wrap: anywhere;
		font: 700 18px/1.3 var(--font-heading);
	}

	.designs {
		display: flex;
		flex-direction: column;
		gap: 2px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.design {
		display: flex;
		align-items: center;
		gap: 12px;
		width: 100%;
		min-height: 52px;
		padding: 6px 8px;
		border: 0;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--text);
		text-align: left;
		cursor: pointer;
	}

	.design:hover:not(:disabled) {
		background: var(--surface-sunken);
	}

	.design:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}

	.design:disabled {
		cursor: default;
		opacity: 0.6;
	}

	.text {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	.name {
		font: 600 15px/1.3 var(--font-body);
		overflow-wrap: anywhere;
	}

	.note {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.actions {
		display: flex;
		justify-content: flex-end;
	}
</style>
