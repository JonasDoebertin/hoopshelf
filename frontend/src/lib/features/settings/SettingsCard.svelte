<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		/** The section's URL name, which the page scrolls to. */
		section: string;
		title: string;
		text?: string;
		/** On the phone the page header names the section; some sections drop their text there too. */
		textOnPhone?: boolean;
		children: Snippet;
	};

	let { section, title, text, textOnPhone = true, children }: Props = $props();

	const id = $props.id();
	const showsTextOnPhone = $derived(Boolean(text) && textOnPhone);
</script>

<section class="settings-card" id={section} aria-labelledby="{id}-title">
	<header class="head" class:title-only-on-phone={!showsTextOnPhone}>
		<h2 class="title" id="{id}-title">{title}</h2>
		{#if text}
			<p class="text" class:hidden-on-phone={!textOnPhone}>{text}</p>
		{/if}
	</header>
	{@render children()}
</section>

<style>
	.settings-card {
		display: flex;
		flex-direction: column;
		gap: 18px;
		scroll-margin-top: 96px;
	}

	.head {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.title {
		margin: 0;
		color: var(--text);
		font: 700 22px/1.3 var(--font-heading);
	}

	.text {
		margin: 0;
		color: var(--text-muted);
		font: 400 15px/1.4 var(--font-body);
	}

	@media (max-width: 639px) {
		.settings-card {
			gap: 14px;
		}

		.title,
		.title-only-on-phone {
			position: absolute;
			width: 1px;
			height: 1px;
			margin: -1px;
			overflow: hidden;
			clip-path: inset(50%);
			white-space: nowrap;
		}

		.text.hidden-on-phone {
			display: none;
		}
	}

	@media (min-width: 640px) {
		.settings-card {
			padding: 28px;
			border: 1px solid var(--border);
			border-radius: 20px;
			background: var(--surface);
		}
	}
</style>
