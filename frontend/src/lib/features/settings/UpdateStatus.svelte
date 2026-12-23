<script lang="ts">
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import LoaderCircle from '@lucide/svelte/icons/loader-circle';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
	import type { About, UpdateStatus } from '#lib/api/about.js';
	import Banner from '#lib/components/Banner.svelte';
	import Button from '#lib/components/Button.svelte';
	import { formatTimeAgo } from '#lib/format/format.js';
	import { t } from '#lib/i18n/index.svelte.js';

	type Props = {
		about: About;
		/** Unset while the check is running. */
		status: UpdateStatus | undefined;
		onretry: () => void;
	};

	let { about, status, onretry }: Props = $props();

	const buildName = $derived(
		about.revision ? `${about.version} (sha-${about.revision})` : about.version
	);

	function checkedLine(checkedAt: string): string {
		const justChecked = Date.now() - new Date(checkedAt).getTime() < 60_000;
		return justChecked
			? t('settings.about.update.checkedNow')
			: t('settings.about.update.checked', { time: formatTimeAgo(checkedAt) });
	}
</script>

<div class="update-status" role="status">
	{#if !status}
		<p class="line checking">
			<LoaderCircle class="icon spinner" size={20} aria-hidden="true" />
			{t('settings.about.update.checking')}
		</p>
	{:else if status.state === 'up_to_date'}
		<div class="line">
			<CircleCheck class="icon success" size={20} aria-hidden="true" />
			<div class="text">
				<p class="headline">{t('settings.about.update.upToDate')}</p>
				{#if status.checked_at}
					<p class="detail">{checkedLine(status.checked_at)}</p>
				{/if}
			</div>
		</div>
	{:else if status.state === 'update_available'}
		<Banner tone="info" align="start" live={false}>
			<span class="banner-title">
				{t('settings.about.update.available', { version: status.latest_version ?? '' })}
			</span>
			<span class="banner-body">
				{t('settings.about.update.availableText', { current: about.version })}
			</span>
			{#if status.latest_release_notes_url}
				<!-- eslint-disable svelte/no-navigation-without-resolve -- an address on GitHub -->
				<a
					class="link"
					href={status.latest_release_notes_url}
					target="_blank"
					rel="noopener noreferrer"
				>
					{t('settings.about.update.releaseNotes')}
				</a>
				<!-- eslint-enable svelte/no-navigation-without-resolve -->
			{/if}
		</Banner>
	{:else if status.state === 'not_a_release'}
		<p class="build">
			{t('settings.about.update.devBuild')}
			<span class="build-name">{buildName}</span>
		</p>
		{#if status.latest_version && status.latest_release_notes_url}
			<!-- eslint-disable svelte/no-navigation-without-resolve -- an address on GitHub -->
			<a
				class="link"
				href={status.latest_release_notes_url}
				target="_blank"
				rel="noopener noreferrer"
			>
				{t('settings.about.update.latestRelease', { version: status.latest_version })}
			</a>
			<!-- eslint-enable svelte/no-navigation-without-resolve -->
		{/if}
	{:else if status.state === 'failed'}
		<div class="line">
			<TriangleAlert class="icon muted" size={20} aria-hidden="true" />
			<p class="headline plain">{t('settings.about.update.failed')}</p>
			<div class="retry">
				<Button type="secondary" size="sm" onclick={onretry}>
					{t('settings.about.update.retry')}
				</Button>
			</div>
		</div>
	{:else}
		<p class="line off">{t('settings.about.update.off')}</p>
	{/if}
</div>

<style>
	.update-status {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	.line {
		display: flex;
		align-items: center;
		gap: 12px;
		min-height: 44px;
		margin: 0;
	}

	.checking,
	.off {
		color: var(--text-muted);
		font: 400 15px/1.35 var(--font-body);
	}

	.line :global(.icon) {
		flex-shrink: 0;
	}

	.line :global(.success) {
		color: var(--success);
	}

	.line :global(.muted) {
		color: var(--text-muted);
	}

	.checking :global(.spinner) {
		color: var(--accent);
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.headline {
		margin: 0;
		color: var(--text);
		font: 600 15px/1.35 var(--font-body);
	}

	.headline.plain {
		flex: 1;
		font-weight: 400;
	}

	.detail {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.4 var(--font-body);
	}

	.retry {
		display: flex;
		align-items: center;
		height: 44px;
	}

	.banner-title,
	.banner-body {
		display: block;
	}

	.banner-title {
		font: 700 15px/1.4 var(--font-body);
	}

	.banner-body {
		line-height: 1.45;
	}

	.link {
		display: inline-flex;
		align-items: center;
		align-self: flex-start;
		min-height: 44px;
		color: var(--accent-ink);
		font: 600 15px/1.3 var(--font-body);
		text-decoration: none;
	}

	.link:hover {
		text-decoration: underline;
	}

	.link:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 2px;
	}

	.build {
		margin: 0;
		color: var(--text-muted);
		font: 400 14px/1.4 var(--font-body);
	}

	.build-name {
		margin-left: 6px;
		font: 400 13px/1.4 var(--font-mono);
	}

	@media (prefers-reduced-motion: no-preference) {
		.checking :global(.spinner) {
			animation: spin 800ms linear infinite;
		}
	}

	@keyframes spin {
		to {
			transform: rotate(360deg);
		}
	}
</style>
