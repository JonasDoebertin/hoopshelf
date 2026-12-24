<script lang="ts">
	import { resolve } from '$app/paths';
	import { t } from '#lib/i18n/index.svelte.js';
	import Logo from './Logo.svelte';

	type Props = {
		size?: 'md' | 'sm';
	};

	let { size = 'md' }: Props = $props();
</script>

<a class="logo-link touch-target" href={resolve('/')} aria-label={t('nav.logo')}>
	<Logo {size} />
</a>

<style>
	.logo-link {
		display: inline-flex;
		border-radius: 10px;
		text-decoration: none;
	}

	.logo-link:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
</style>
