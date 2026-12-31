<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { modal } from '#lib/a11y/modal.js';
	import type { About, LicenseDetail, Licenses } from '#lib/api/about.js';
	import type { CategoryList, TagOut } from '#lib/api/editing.js';
	import type { Settings } from '#lib/api/settings.js';
	import Badge from '#lib/components/Badge.svelte';
	import Button from '#lib/components/Button.svelte';
	import IconButton from '#lib/components/IconButton.svelte';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import LicenseList from './LicenseList.svelte';
	import LicenseText from './LicenseText.svelte';
	import SettingsPage from './SettingsPage.svelte';

	type Props = {
		settings: Settings;
		categoryList: CategoryList;
		tags: TagOut[];
		about: About;
		content:
			| { kind: 'list'; groups: Licenses['groups'] }
			| { kind: 'text'; license: LicenseDetail | null };
	};

	let { settings, categoryList, tags, about, content }: Props = $props();

	const id = $props.id();
	const phone = new MediaQuery('max-width: 639px');

	const aboutPath = resolve('/settings/[[section=settingsSection]]', { section: 'about' });
	const listPath = resolve('/settings/licenses');
	const backPath = $derived(content.kind === 'text' ? listPath : aboutPath);
	const license = $derived(content.kind === 'text' ? content.license : null);
	const title = $derived(license?.name ?? t('settings.about.libraries'));
	const subtitle = $derived.by(() => {
		if (license) return `${license.version} · ${license.license}`;
		if (content.kind === 'text') return undefined;
		return `${t('settings.title')} · ${t('settings.about.libraryCount', { count: about.library_count })}`;
	});

	function closeDialog() {
		void goto(aboutPath, { replaceState: true });
	}
</script>

{#snippet body(headingLevel: 2 | 3)}
	{#if content.kind === 'list'}
		<LicenseList groups={content.groups} {headingLevel} />
	{:else}
		<LicenseText {license} />
	{/if}
{/snippet}

{#if phone.current}
	<PhonePageHeader {title} {subtitle} backHref={backPath} />
	<h1 class="visually-hidden">{title}</h1>
	<div class="phone-content">
		{@render body(2)}
	</div>
{:else}
	<SettingsPage {settings} {categoryList} {tags} {about} section="about" />
	<dialog class="dialog" aria-labelledby="{id}-title" {@attach modal(closeDialog)}>
		<div class="panel">
			{#if content.kind === 'text'}
				<header class="head">
					<IconButton
						icon={ChevronLeft}
						label={t('settings.licenses.back')}
						variant="plain"
						href={listPath}
					/>
					<div class="head-text">
						<h2 class="title" id="{id}-title">{title}</h2>
						{#if license}
							<div class="meta">
								<span class="version">{license.version}</span>
								<Badge>{license.license}</Badge>
							</div>
						{/if}
					</div>
				</header>
			{:else}
				<h2 class="title" id="{id}-title">{title}</h2>
			{/if}
			<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
			<div class="scroll" role="region" aria-labelledby="{id}-title" tabindex="0">
				{@render body(3)}
			</div>
			<div class="actions">
				<Button type="secondary" data-initial-focus onclick={closeDialog}>
					{t('common.close')}
				</Button>
			</div>
		</div>
	</dialog>
{/if}

<style>
	.phone-content {
		padding: 16px;
	}

	.dialog {
		width: 760px;
		max-width: calc(100vw - 32px);
		height: min(calc(100dvh - 128px), 1040px);
		padding: 0;
		border: 0;
		border-radius: 20px;
		background: var(--surface);
		box-shadow: var(--shadow-lg);
		color: var(--text);
		overflow: hidden;
	}

	.dialog[open] {
		display: flex;
	}

	.dialog::backdrop {
		background: color-mix(in srgb, var(--text) 45%, transparent);
	}

	.panel {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 16px;
		min-width: 0;
		min-height: 0;
		padding: 24px;
	}

	.head {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.head-text {
		display: flex;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.title {
		margin: 0;
		font: 700 22px/1.3 var(--font-heading);
		overflow-wrap: anywhere;
	}

	.meta {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.version {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-mono);
	}

	.scroll {
		flex: 1;
		min-height: 0;
		padding-right: 12px;
		overflow-y: auto;
	}

	.scroll:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.actions {
		display: flex;
		justify-content: flex-end;
		padding-top: 8px;
	}

	@media (max-width: 1199px) {
		.dialog {
			width: 720px;
		}
	}
</style>
