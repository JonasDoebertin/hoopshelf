<script lang="ts">
	import type { Snippet } from 'svelte';
	import Upload from '@lucide/svelte/icons/upload';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import Button from '#lib/components/Button.svelte';
	import LogoLink from '#lib/components/LogoLink.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { currentMark } from '#lib/navigation.js';
	import { takeChosenFiles, ZIP_ACCEPT } from './zip-picker.js';

	type Props = {
		toReviewCount: number;
		onupload: (files: File[]) => void;
		/** The search field, shown on the laptop. */
		search?: Snippet;
	};

	let { toReviewCount, onupload, search }: Props = $props();

	let fileInput = $state<HTMLInputElement>();

	const sections = $derived([
		{ href: resolve('/'), label: t('nav.library'), count: 0 },
		{ href: resolve('/to-review'), label: t('nav.toReview'), count: toReviewCount },
		{
			href: resolve('/settings/[[section=settingsSection]]', {}),
			label: t('nav.settings'),
			count: 0
		}
	]);
</script>

<header class="top-bar" data-testid="top-bar">
	<span class="logo">
		<LogoLink />
	</span>
	<nav class="sections" aria-label={t('nav.main')}>
		{#each sections as section (section.href)}
			<a
				class="section touch-target"
				href={section.href}
				aria-current={currentMark(section.href, page.url.pathname)}
			>
				{section.label}
				{#if section.count > 0}
					<span class="count">{section.count}</span>
				{/if}
			</a>
		{/each}
	</nav>
	<div class="search">
		{@render search?.()}
	</div>
	<Button icon={Upload} onclick={() => fileInput?.click()}>{t('nav.upload')}</Button>
	<input
		bind:this={fileInput}
		type="file"
		accept={ZIP_ACCEPT}
		multiple
		hidden
		data-testid="upload-input"
		onchange={(event) => onupload(takeChosenFiles(event.currentTarget))}
	/>
</header>

<style>
	.top-bar {
		position: sticky;
		top: 0;
		z-index: 10;
		display: flex;
		align-items: center;
		gap: 12px;
		height: 72px;
		padding: 0 24px;
		border-bottom: 1px solid var(--border);
		background: var(--surface);
	}

	.logo {
		display: flex;
	}

	.sections {
		display: flex;
		align-items: center;
		gap: 4px;
	}

	.section {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		height: 44px;
		padding: 0 14px;
		border-radius: 10px;
		color: var(--text-muted);
		font: 600 15px/1.2 var(--font-body);
		text-decoration: none;
		white-space: nowrap;
	}

	.section:hover {
		background: var(--surface-sunken);
	}

	.section[aria-current] {
		background: var(--accent-soft);
		color: var(--accent-ink);
	}

	.section:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.count {
		padding: 1px 7px;
		border-radius: var(--radius-pill);
		background: var(--secondary-ink);
		color: var(--text-inverse);
		font: 700 12px/1.3 var(--font-body);
	}

	.search {
		display: none;
	}

	@media (max-width: 767px) {
		.logo :global(.wordmark) {
			display: none;
		}
	}

	@media (min-width: 1200px) {
		.top-bar {
			gap: 28px;
			padding: 0 32px;
		}

		.section {
			height: 40px;
		}

		.search {
			display: block;
			flex: 1;
			min-width: 0;
		}
	}

	@media (min-width: 640px) {
		/* The gutter kept free for a classic scrollbar continues the bar instead of showing a strip. */
		:global(html):has(.top-bar) {
			background: linear-gradient(var(--surface) 71px, var(--border) 71px 72px, var(--bg) 72px)
				fixed;
		}
	}

	@media (max-width: 639px) {
		.top-bar {
			display: none;
		}
	}

	@media (prefers-reduced-motion: no-preference) {
		.section {
			transition: background-color 120ms ease;
		}
	}
</style>
