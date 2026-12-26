<script lang="ts">
	import FolderDown from '@lucide/svelte/icons/folder-down';
	import { t } from '#lib/i18n/index.svelte.js';
	import Button from './Button.svelte';
	import { takeChosenFiles, ZIP_ACCEPT } from './zip-picker.js';

	type Props = {
		variant?: 'default' | 'window';
		onfiles?: (files: File[]) => void;
	};

	let { variant = 'default', onfiles }: Props = $props();

	let input = $state<HTMLInputElement>();

	function carriesFiles(event: DragEvent): boolean {
		return event.dataTransfer?.types.includes('Files') ?? false;
	}

	function allowDrop(event: DragEvent) {
		if (!onfiles || !carriesFiles(event)) return;
		event.preventDefault();
		if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
	}

	function drop(event: DragEvent) {
		if (!onfiles || !carriesFiles(event)) return;
		event.preventDefault();
		onfiles([...(event.dataTransfer?.files ?? [])]);
	}
</script>

<div class="dropzone {variant}" role="group" ondragover={allowDrop} ondrop={drop}>
	<span class="icon" aria-hidden="true">
		<FolderDown size={variant === 'window' ? 40 : 26} />
	</span>
	{#if variant === 'window'}
		<p class="title">{t('upload.dropzone.window')}</p>
	{:else}
		<p class="title">{t('upload.dropzone.title')}</p>
		<p class="hint">{t('upload.dropzone.hint')}</p>
		{#if onfiles}
			<Button type="secondary" onclick={() => input?.click()}>{t('upload.dropzone.choose')}</Button>
			<input
				bind:this={input}
				type="file"
				accept={ZIP_ACCEPT}
				multiple
				hidden
				onchange={(event) => onfiles(takeChosenFiles(event.currentTarget))}
			/>
		{/if}
	{/if}
</div>

<style>
	.dropzone {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 12px;
		min-height: 240px;
		padding: 24px;
		border: 2px dashed var(--accent);
		border-radius: 20px;
		background: var(--accent-soft);
		text-align: center;
	}

	.window {
		width: 100%;
		height: 100%;
		border-width: 3px;
	}

	.icon {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 56px;
		height: 56px;
		border-radius: var(--radius-pill);
		background: var(--surface);
		color: var(--accent);
	}

	.window .icon {
		width: 88px;
		height: 88px;
	}

	.title {
		margin: 0;
		color: var(--text);
		font: 700 20px/1.3 var(--font-heading);
	}

	.window .title {
		font-size: 32px;
		line-height: 1.2;
	}

	.hint {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.4 var(--font-body);
	}
</style>
