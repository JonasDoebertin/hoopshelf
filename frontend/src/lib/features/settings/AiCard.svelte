<script lang="ts">
	import { onDestroy, onMount, tick } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import CircleX from '@lucide/svelte/icons/circle-x';
	import Badge from '#lib/components/Badge.svelte';
	import Button from '#lib/components/Button.svelte';
	import Field from '#lib/components/Field.svelte';
	import Textarea from '#lib/components/Textarea.svelte';
	import Toggle from '#lib/components/Toggle.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { type AiForm, connectionTestText } from './ai-form.svelte.js';
	import SettingsCard from './SettingsCard.svelte';

	type Props = { form: AiForm };

	let { form }: Props = $props();

	const ENDPOINT_MAX_LENGTH = 2000;
	const API_KEY_MAX_LENGTH = 1000;

	const phone = new MediaQuery('max-width: 639px');
	let endpointInput = $state<HTMLInputElement>();
	let keyInput = $state<HTMLInputElement>();

	async function switchTo(enabled: boolean) {
		const saved = form.setEnabled(enabled);
		if (enabled && !form.endpoint.trim()) {
			await tick();
			endpointInput?.focus();
		}
		await saved;
	}

	/** Switched on elsewhere, such as in the phone menu, it still waits for an endpoint. */
	onMount(() => {
		if (form.enabled && !form.endpoint.trim()) endpointInput?.focus();
	});

	onDestroy(() => void form.forgetUnsavedSwitch());

	let confirmingKeyRemoval = $state(false);
	let removingKey = $state(false);

	/** The key cannot be read back, so she confirms before it is gone. */
	async function removeKey() {
		removingKey = true;
		try {
			await form.removeKey();
		} finally {
			removingKey = false;
			confirmingKeyRemoval = false;
		}
		await tick();
		keyInput?.focus();
	}

	function saveExtraParams() {
		if (form.checkExtraParams()) void form.save();
	}
</script>

<SettingsCard section="ai" title={t('settings.ai.title')} text={t('settings.ai.text')}>
	<div class="switch">
		<Toggle
			label={phone.current ? t('settings.ai.toggleShort') : t('settings.ai.toggle')}
			checked={form.enabled}
			onchange={(checked: boolean) => void switchTo(checked)}
		/>
	</div>
	{#if form.enabled}
		<div class="connection">
			<Field
				label={t('settings.ai.endpoint')}
				bind:value={form.endpoint}
				bind:element={endpointInput}
				error={form.errors.endpoint}
				hint={form.endpointHint}
				monospace
				inputmode="url"
				autocomplete="off"
				spellcheck={false}
				placeholder="https://"
				maxlength={ENDPOINT_MAX_LENGTH}
				onblur={() => void form.save()}
			/>
			<div class="key">
				<Field
					label={t('settings.ai.apiKey')}
					kind="password"
					bind:value={form.apiKey}
					bind:element={keyInput}
					placeholder={form.keyPlaceholder}
					hint={form.keyHint}
					error={form.errors.apiKey}
					autocomplete="off"
					maxlength={API_KEY_MAX_LENGTH}
					onblur={() => void form.save()}
				/>
				{#if form.stored.api_key_set}
					<button
						type="button"
						class="remove-key touch-target"
						onclick={() => (confirmingKeyRemoval = true)}
					>
						{t('settings.ai.removeKey')}
					</button>
				{/if}
			</div>
		</div>
		<Textarea
			label={t('settings.ai.extraParams')}
			bind:value={form.extraParams}
			error={form.errors.extraParams}
			monospace
			rows={4}
			onblur={saveExtraParams}
		/>
		<div class="test">
			<Button type="secondary" loading={form.testing} onclick={() => void form.testConnection()}>
				{t('settings.ai.test')}
			</Button>
			<div class="test-result" role="status">
				{#if form.testResult?.ok}
					<Badge tone="success">{connectionTestText(form.testResult)}</Badge>
				{:else if form.testResult || form.testError}
					<p class="test-failed">
						<CircleX class="icon" size={16} aria-hidden="true" />
						{form.testResult ? connectionTestText(form.testResult) : form.testError}
					</p>
				{/if}
			</div>
		</div>
	{/if}
</SettingsCard>

<ConfirmPrompt
	bind:open={confirmingKeyRemoval}
	title={t('settings.ai.removeKeyTitle')}
	text={t('settings.ai.removeKeyText')}
	confirmLabel={t('settings.ai.removeKey')}
	cancelLabel={t('common.cancel')}
	tone="danger"
	confirming={removingKey}
	onconfirm={() => void removeKey()}
/>

<style>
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

	.connection {
		display: grid;
		gap: 16px;
	}

	.key {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 6px;
		min-width: 0;
	}

	.key > :global(*:first-child) {
		align-self: stretch;
	}

	.remove-key {
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--text-muted);
		font: 600 13px/1.3 var(--font-body);
		text-decoration: underline;
		cursor: pointer;
	}

	.remove-key:hover {
		color: var(--text);
	}

	.remove-key:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
		border-radius: 2px;
	}

	.test {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 12px;
	}

	.test-result {
		display: flex;
		min-width: 0;
	}

	.test-failed {
		display: flex;
		align-items: center;
		gap: 6px;
		margin: 0;
		color: var(--danger);
		font: 600 13px/1.4 var(--font-body);
	}

	.test-failed :global(.icon) {
		flex-shrink: 0;
	}

	@media (min-width: 1200px) {
		.connection {
			grid-template-columns: minmax(0, 5fr) minmax(0, 3fr);
			align-items: start;
		}
	}
</style>
