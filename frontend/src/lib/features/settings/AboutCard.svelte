<script lang="ts">
	import { untrack } from 'svelte';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import { resolve } from '$app/paths';
	import type { About } from '#lib/api/about.js';
	import { ApiFailure } from '#lib/api/failure.js';
	import { errorMessage } from '#lib/api/errors.js';
	import { updateSettings } from '#lib/api/settings.js';
	import FactRow from '#lib/components/FactRow.svelte';
	import LogoMark from '#lib/components/LogoMark.svelte';
	import Toggle from '#lib/components/Toggle.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import { UpdateCheck } from './update-check.svelte.js';
	import UpdateStatus from './UpdateStatus.svelte';

	type Props = {
		about: About;
		updateCheckEnabled: boolean;
	};

	let { about, updateCheckEnabled = $bindable() }: Props = $props();

	const LOGO_SIZE = 40;
	const OFF = {
		state: 'off',
		latest_version: null,
		latest_release_notes_url: null,
		checked_at: null
	} as const;

	const id = $props.id();
	const updateCheck = new UpdateCheck();
	const licensesPath = resolve('/settings/licenses');
	const ownLicensePath = resolve('/settings/licenses/[id=integer]', { id: 0 });
	const status = $derived(updateCheckEnabled ? updateCheck.status : OFF);
	const sourceCodeName = $derived(about.repository_url.replace(/^https?:\/\//, ''));

	/** The switch the check follows; another tab may flip it while this one shows. */
	let followed: boolean | undefined;

	$effect(() => {
		const enabled = updateCheckEnabled;
		untrack(() => {
			if (enabled === followed) return;
			followed = enabled;
			if (enabled) void updateCheck.run();
			else updateCheck.reset();
		});
	});

	async function switchUpdateCheck(enabled: boolean) {
		followed = enabled;
		updateCheckEnabled = enabled;
		try {
			await updateSettings({ update_check_enabled: enabled });
		} catch (failure) {
			followed = !enabled;
			updateCheckEnabled = !enabled;
			toasts.show(errorMessage(failure instanceof ApiFailure ? failure.body : undefined), {
				tone: 'danger'
			});
			return;
		}
		if (enabled) void updateCheck.run();
		else updateCheck.reset();
	}
</script>

<section class="about-card" id="about" aria-labelledby="{id}-title">
	<h2 class="visually-hidden" id="{id}-title">{t('settings.about.title')}</h2>
	<div class="identity">
		<LogoMark size={LOGO_SIZE} />
		<div class="name">
			<p class="app">Hoopshelf</p>
			<p class="version">
				{t('settings.about.version')}
				<span class="number">{about.version}</span>
			</p>
		</div>
	</div>
	<div class="facts">
		<FactRow
			label={t('settings.about.madeBy')}
			value={about.maker_name}
			href={about.maker_url}
			external
		/>
		<FactRow
			label={t('settings.about.sourceCode')}
			value={sourceCodeName}
			href={about.repository_url}
			external
		/>
		<FactRow label={t('settings.about.license')} value={about.license} href={ownLicensePath} />
	</div>
	<UpdateStatus {about} {status} onretry={() => void updateCheck.run({ refresh: true })} />
	<div class="update-check">
		<div class="switch">
			<Toggle
				label={t('settings.about.updateCheck')}
				checked={updateCheckEnabled}
				onchange={(enabled: boolean) => void switchUpdateCheck(enabled)}
			/>
		</div>
		<p class="hint">{t('settings.about.updateCheckHint')}</p>
	</div>
	<a class="libraries" href={licensesPath}>
		<span class="libraries-label">{t('settings.about.libraries')}</span>
		<span class="libraries-count">
			{t('settings.about.libraryCount', { count: about.library_count })}
		</span>
		<ChevronRight class="icon" size={18} aria-hidden="true" />
	</a>
</section>

<style>
	.about-card {
		display: flex;
		flex-direction: column;
		gap: 18px;
		min-width: 0;
		scroll-margin-top: 96px;
	}

	.identity {
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.name {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.app {
		margin: 0;
		color: var(--text);
		font: 700 22px/1.3 var(--font-heading);
	}

	.version {
		display: flex;
		align-items: center;
		gap: 5px;
		margin: 0;
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.number {
		font: 400 13px/1.3 var(--font-mono);
	}

	.facts {
		display: flex;
		flex-direction: column;
		border-top: 1px solid var(--border);
	}

	.update-check {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.switch {
		padding: 4px 16px;
		border-radius: 12px;
		background: var(--surface-sunken);
	}

	.switch :global(.toggle) {
		display: flex;
		width: 100%;
		font-weight: 600;
	}

	.hint {
		margin: 0;
		color: var(--text-muted);
		font: 400 13px/1.45 var(--font-body);
	}

	.libraries {
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 52px;
		padding: 0 12px 0 16px;
		border: 1px solid var(--border);
		border-radius: 12px;
		color: var(--text);
		text-decoration: none;
	}

	.libraries:hover {
		background: var(--surface-sunken);
	}

	.libraries:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.libraries-label {
		flex: 1;
		font: 600 15px/1.35 var(--font-body);
	}

	.libraries-count {
		color: var(--text-muted);
		font: 400 14px/1.3 var(--font-body);
	}

	.libraries :global(.icon) {
		flex-shrink: 0;
		color: var(--text-muted);
	}

	@media (max-width: 639px) {
		.about-card {
			gap: 16px;
			padding: 16px;
			border: 1px solid var(--border);
			border-radius: 14px;
			background: var(--surface);
		}
	}

	@media (min-width: 640px) {
		.about-card {
			padding: 28px;
			border: 1px solid var(--border);
			border-radius: 20px;
			background: var(--surface);
		}
	}
</style>
