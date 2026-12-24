<script lang="ts">
	import { untrack } from 'svelte';
	import { ApiFailure } from '#lib/api/failure.js';
	import { errorMessage } from '#lib/api/errors.js';
	import { refreshLibrary } from '#lib/api/refresh-library.js';
	import { type PreferredFormat, type Settings, updateSettings } from '#lib/api/settings.js';
	import { t } from '#lib/i18n/index.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import SettingsCard from './SettingsCard.svelte';

	type Props = {
		preferredFormat: PreferredFormat;
		choices: Settings['preferred_format_choices'];
	};

	let { preferredFormat = $bindable(), choices }: Props = $props();

	const id = $props.id();

	/** Only the answer to the latest choice counts; an older one may arrive after it. */
	let latestChoice = 0;
	let latestFailed = false;
	let unanswered = 0;
	/** What the server last said it holds; a choice still on its way is not stored yet. */
	let stored: PreferredFormat = untrack(() => preferredFormat);

	async function choose(code: PreferredFormat) {
		if (code === preferredFormat) return;
		if (unanswered === 0) stored = preferredFormat;
		const choice = ++latestChoice;
		latestFailed = false;
		unanswered += 1;
		preferredFormat = code;
		try {
			stored = (await updateSettings({ preferred_format: code })).preferred_format;
			if (choice !== latestChoice && !latestFailed) return;
			preferredFormat = stored;
			void refreshLibrary();
		} catch (failure) {
			if (choice !== latestChoice) return;
			latestFailed = true;
			preferredFormat = stored;
			toasts.show(errorMessage(failure instanceof ApiFailure ? failure.body : undefined), {
				tone: 'danger'
			});
		} finally {
			unanswered -= 1;
		}
	}
</script>

<SettingsCard
	section="preferred-format"
	title={t('settings.preferredFormat.title')}
	text={t('settings.preferredFormat.text')}
>
	<div class="tiles" role="radiogroup" aria-label={t('settings.preferredFormat.title')}>
		{#each choices as choice (choice.code)}
			<label class="tile" class:selected={choice.code === preferredFormat}>
				<input
					class="choice-input"
					type="radio"
					name="{id}-format"
					value={choice.code}
					checked={choice.code === preferredFormat}
					onchange={() => void choose(choice.code)}
				/>
				<span class="top">
					<span class="code">{choice.code}</span>
					<span class="radio" aria-hidden="true"></span>
				</span>
				<span class="machines">{choice.machines}</span>
			</label>
		{/each}
	</div>
</SettingsCard>

<style>
	.tiles {
		display: grid;
		grid-template-columns: repeat(4, minmax(0, 1fr));
		gap: 12px;
	}

	.tile {
		position: relative;
		display: flex;
		flex-direction: column;
		gap: 2px;
		min-height: 64px;
		padding: 12px 14px;
		border: 1px solid var(--border-strong);
		border-radius: 12px;
		background: var(--surface);
		cursor: pointer;
	}

	.tile:hover {
		border-color: var(--accent);
	}

	.tile.selected {
		padding: 11px 13px;
		border: 2px solid var(--accent);
		background: var(--accent-soft);
	}

	.tile:has(input:focus-visible) {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	.top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}

	.code {
		color: var(--text);
		font: 600 16px/1.3 var(--font-mono);
	}

	.selected .code {
		color: var(--accent-ink);
	}

	.radio {
		flex-shrink: 0;
		width: 18px;
		height: 18px;
		border: 1.5px solid var(--border-input);
		border-radius: 50%;
		background: var(--surface);
	}

	.selected .radio {
		border: 6px solid var(--accent);
	}

	.machines {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}

	.choice-input {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		opacity: 0;
		cursor: pointer;
	}

	@media (max-width: 639px) {
		.tiles {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}
</style>
