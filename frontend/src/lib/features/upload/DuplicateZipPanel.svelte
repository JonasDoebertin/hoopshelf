<script lang="ts">
	import ArrowRight from '@lucide/svelte/icons/arrow-right';
	import CopyCheck from '@lucide/svelte/icons/copy-check';
	import X from '@lucide/svelte/icons/x';
	import type { components } from '#lib/api/schema.js';
	import Button from '#lib/components/Button.svelte';
	import IconButton from '#lib/components/IconButton.svelte';
	import PatternLink from '#lib/components/PatternLink.svelte';
	import { formatDate } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { patternPath } from '#lib/navigation.js';

	type Props = {
		filename: string;
		/** The patterns made from this ZIP, at least one. */
		existing: components['schemas']['PatternSummary'][];
		uploadedAt: string;
		onopen: (event: MouseEvent) => void;
		onclose: () => void;
		variant?: 'corner' | 'phone';
	};

	let { filename, existing, uploadedAt, onopen, onclose, variant = 'corner' }: Props = $props();

	const id = $props.id();
	const several = $derived(existing.length > 1);
</script>

<section
	class="panel {variant}"
	role="status"
	aria-labelledby="{id}-title"
	aria-describedby="{id}-text"
>
	<div class="head">
		{#if variant === 'corner'}
			<span class="icon" aria-hidden="true">
				<CopyCheck size={20} />
			</span>
		{/if}
		<span class="text">
			<span class="title" id="{id}-title">
				{several ? t('upload.duplicate.titleSeveral') : t('upload.duplicate.title')}
			</span>
			<span class="body" id="{id}-text">
				{t('upload.duplicate.text', { name: filename, date: formatDate(uploadedAt) })}
			</span>
		</span>
		{#if variant === 'corner'}
			<IconButton icon={X} label={t('upload.close')} variant="plain" size={36} onclick={onclose} />
		{/if}
	</div>
	<ul class="patterns">
		{#each existing as pattern (pattern.id)}
			<li><PatternLink {pattern} href={patternPath(pattern)} onclick={onopen} /></li>
		{/each}
	</ul>
	{#if !several}
		<Button
			wide
			href={patternPath(existing[0])}
			icon={variant === 'phone' ? ArrowRight : undefined}
			onclick={onopen}
		>
			{t('upload.duplicate.open')}
		</Button>
	{/if}
	{#if variant === 'phone'}
		<Button type="secondary" wide onclick={onclose}>{t('upload.close')}</Button>
	{/if}
</section>

<style>
	.panel {
		display: flex;
		flex-direction: column;
		gap: 14px;
		width: 360px;
		max-width: 100%;
		padding: 20px;
		border: 1px solid var(--border);
		border-radius: var(--radius-lg);
		background: var(--surface);
		box-shadow: var(--shadow-lg);
	}

	.phone {
		width: 100%;
		border-radius: var(--radius-xl);
	}

	.phone .title {
		font: 700 20px/1.25 var(--font-heading);
	}

	.phone .body {
		font-size: 15px;
		line-height: 1.45;
	}

	/* Three patterns fit; the rest scrolls. */
	.patterns {
		display: flex;
		flex-direction: column;
		gap: 8px;
		max-height: 232px;
		margin: 0;
		padding: 0;
		overflow-y: auto;
		list-style: none;
	}

	.head {
		display: flex;
		gap: 12px;
	}

	.icon {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 40px;
		height: 40px;
		border-radius: 10px;
		background: var(--info-soft);
		color: var(--info);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
	}

	.title {
		color: var(--text);
		font: 700 16px/1.3 var(--font-body);
	}

	.body {
		color: var(--text-muted);
		font: 400 14px/1.4 var(--font-body);
		overflow-wrap: anywhere;
	}
</style>
