<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { errorMessage } from '#lib/api/errors.js';
	import { ApiFailure } from '#lib/api/failure.js';
	import { signIn } from '#lib/api/session.js';
	import Button from '#lib/components/Button.svelte';
	import Field from '#lib/components/Field.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { forgetHandedOverChangesUnlessFor } from '#lib/stores/editor.svelte.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	let password = $state('');
	let error = $state('');
	let pending = $state(false);
	let field = $state<HTMLInputElement>();

	const forgotText = $derived.by(() => {
		if (data.passwordSource === 'env') return t('signIn.forgotEnv');
		if (data.passwordSource === 'settings') return t('signIn.forgotSettings');
		return '';
	});

	onMount(() => field?.focus());

	async function openLibrary(event: SubmitEvent) {
		event.preventDefault();
		if (pending) return;
		if (!password) {
			field?.focus();
			return;
		}
		pending = true;
		error = '';
		try {
			await signIn(password);
		} catch (failure) {
			error = errorMessage(failure instanceof ApiFailure ? failure.body : undefined);
			pending = false;
			await tick();
			field?.focus();
			return;
		}
		forgetHandedOverChangesUnlessFor(data.next);
		const letHerTryAgain = () => undefined;
		await openPage(data.next)
			.catch(() => openPage(resolve('/')))
			.catch(letHerTryAgain);
		pending = false;
	}

	function openPage(path: string): Promise<void> {
		// eslint-disable-next-line svelte/no-navigation-without-resolve -- data.next is a path of this app, checked by destinationAfterSignIn
		return goto(path, { replace: true, refreshAll: true });
	}
</script>

<main class="sign-in">
	<form class="card" novalidate onsubmit={openLibrary}>
		<svg class="mark" width="72" height="72" viewBox="0 0 72 72" aria-hidden="true">
			<circle class="hoop" cx="36" cy="36" r="33" />
			<circle class="stitch" cx="36" cy="36" r="16.5" />
		</svg>
		<h1>Hoopshelf</h1>
		<p class="text">{t('signIn.text')}</p>
		<Field
			label={t('signIn.password')}
			kind="password"
			autocomplete="current-password"
			bind:value={password}
			bind:element={field}
			{error}
			oninput={() => (error = '')}
		/>
		<Button submit wide loading={pending}>{t('signIn.submit')}</Button>
		{#if forgotText}
			<p class="forgot">{forgotText}</p>
		{/if}
	</form>
</main>

<style>
	.sign-in {
		display: flex;
		flex: 1;
		align-items: center;
		justify-content: center;
		min-height: 100dvh;
		padding: 20px;
		background: var(--bg);
	}

	.card {
		--field-height: 48px;
		--button-height: 52px;

		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 20px;
		width: 100%;
		max-width: 440px;
		padding: 40px;
		border: 1px solid var(--border);
		border-radius: 24px;
		background: var(--surface);
		box-shadow: var(--shadow-sm);
	}

	.mark {
		flex-shrink: 0;
		fill: none;
	}

	.hoop {
		stroke: var(--accent);
		stroke-width: 6;
	}

	.stitch {
		stroke: var(--secondary-strong);
		stroke-width: 3;
		stroke-dasharray: 5 4;
	}

	h1 {
		margin: 0;
		color: var(--text);
		font: 700 28px/1.3 var(--font-heading);
	}

	.text,
	.forgot {
		width: 100%;
		margin: 0;
		color: var(--text-muted);
		text-align: center;
	}

	.text {
		font: 400 15px/1.35 var(--font-body);
	}

	.forgot {
		font: 400 13px/1.3 var(--font-body);
		overflow-wrap: anywhere;
	}

	@media (max-width: 639px) {
		.card {
			padding: 24px;
		}
	}
</style>
