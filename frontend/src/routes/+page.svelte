<script lang="ts">
	import Upload from '@lucide/svelte/icons/upload';
	import { MediaQuery } from 'svelte/reactivity';
	import { resolve } from '$app/paths';
	import Button from '#lib/components/Button.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import { takeChosenFiles, ZIP_ACCEPT } from '#lib/components/zip-picker.js';
	import LibraryView from '#lib/features/library/LibraryView.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { upload } from '#lib/stores/upload.svelte.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const tabletOrLaptop = new MediaQuery('min-width: 640px');

	let fileInput = $state<HTMLInputElement>();
</script>

<LibraryView
	firstPage={data.firstPage}
	listParams={data.listParams}
	cancelFirstPage={data.cancelFirstPage}
	summary={data.summary}
>
	{#snippet firstRun()}
		<div class="empty-library">
			<EmptyState title={t('library.empty.title')} text={t('library.empty.text')}>
				<span class="first-upload">
					{#if tabletOrLaptop.current}
						<Button icon={Upload} onclick={() => fileInput?.click()}>
							{t('library.empty.action')}
						</Button>
						<input
							bind:this={fileInput}
							type="file"
							accept={ZIP_ACCEPT}
							multiple
							hidden
							onchange={(event) => void upload.start(takeChosenFiles(event.currentTarget))}
						/>
					{:else}
						<Button href={resolve('/upload')} icon={Upload} wide>
							{t('library.empty.action')}
						</Button>
					{/if}
				</span>
			</EmptyState>
			<p class="drop-hint">{t('library.empty.dropHint')}</p>
		</div>
	{/snippet}
</LibraryView>

<style>
	.empty-library {
		display: flex;
		flex: 1;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 8px;
		padding: 0 8px;
		--empty-state-padding: 24px 16px;
	}

	.first-upload {
		width: 100%;
	}

	.drop-hint {
		display: none;
		margin: 0;
		color: var(--text-muted);
		font: 400 14px/1.4 var(--font-body);
	}

	@media (min-width: 640px) {
		.empty-library {
			padding: 0 48px 120px;
			--empty-state-padding: 32px;
		}

		.first-upload {
			width: auto;
		}
	}

	@media (min-width: 1200px) {
		.empty-library {
			padding: 0 0 80px;
			--empty-state-width: 560px;
		}

		.drop-hint {
			display: block;
		}
	}
</style>
