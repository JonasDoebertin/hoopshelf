<script lang="ts">
	import { ApiFailure } from '#lib/api/failure.js';
	import { errorMessage } from '#lib/api/errors.js';
	import { type PasswordStatus, removePassword, setPassword } from '#lib/api/settings.js';
	import Button from '#lib/components/Button.svelte';
	import Field from '#lib/components/Field.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { toasts } from '#lib/stores/toasts.svelte.js';
	import SettingsCard from './SettingsCard.svelte';

	type Props = { password: PasswordStatus };

	let { password = $bindable() }: Props = $props();

	const LOCKED_PLACEHOLDER = '••••••••••';

	let draft = $state('');
	let busy = $state<'save' | 'remove' | null>(null);
	let error = $state<string | undefined>();
	let removePromptOpen = $state(false);

	const canSave = $derived(draft.trim().length > 0 && busy === null);

	async function run(
		action: 'save' | 'remove',
		request: () => Promise<{ password: PasswordStatus }>
	) {
		busy = action;
		error = undefined;
		try {
			({ password } = await request());
			return true;
		} catch (failure) {
			error = errorMessage(failure instanceof ApiFailure ? failure.body : undefined);
			return false;
		} finally {
			busy = null;
		}
	}

	async function save(event?: SubmitEvent) {
		event?.preventDefault();
		if (!canSave) return;
		if (await run('save', () => setPassword(draft))) {
			draft = '';
			toasts.show(t('settings.password.saved'));
		}
	}

	async function remove() {
		const removed = await run('remove', removePassword);
		removePromptOpen = false;
		if (removed) {
			draft = '';
			toasts.show(t('settings.password.removed'));
		}
	}
</script>

<SettingsCard
	section="password"
	title={t('settings.password.title')}
	text={t('settings.password.text')}
>
	{#if password.locked_by_env}
		<Field
			label={t('settings.password.field')}
			value={LOCKED_PLACEHOLDER}
			hint={t('settings.password.locked')}
			locked
		/>
	{:else}
		<form class="form" onsubmit={save}>
			<Field
				label={t('settings.password.field')}
				kind="password"
				bind:value={draft}
				hint={password.set ? t('settings.password.isSet') : undefined}
				{error}
				autocomplete="new-password"
				maxlength={200}
			/>
			<div class="actions">
				<Button submit loading={busy === 'save'} disabled={!canSave}>
					{t('settings.password.save')}
				</Button>
				{#if password.set}
					<Button
						type="secondary"
						loading={busy === 'remove'}
						disabled={busy !== null}
						onclick={() => (removePromptOpen = true)}
					>
						{t('settings.password.remove')}
					</Button>
				{/if}
			</div>
		</form>
	{/if}
</SettingsCard>

<ConfirmPrompt
	bind:open={removePromptOpen}
	title={t('settings.password.removeTitle')}
	text={t('settings.password.removeText')}
	confirmLabel={t('settings.password.remove')}
	tone="danger"
	confirming={busy === 'remove'}
	onconfirm={remove}
/>

<style>
	.form {
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 12px;
	}
</style>
