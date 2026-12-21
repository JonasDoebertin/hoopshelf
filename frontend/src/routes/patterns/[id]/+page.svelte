<script lang="ts">
	import ImageIcon from '@lucide/svelte/icons/image';
	import Pencil from '@lucide/svelte/icons/pencil';
	import { resolve } from '$app/paths';
	import Button from '#lib/components/Button.svelte';
	import PhonePageHeader from '#lib/components/PhonePageHeader.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const pattern = $derived(data.pattern);
	// The edit route arrives with M8; until then the link is built on the resolved detail path.
	const editHref = $derived(`${resolve('/patterns/[id]', { id: String(pattern.id) })}/edit`);
	const coverSrc = $derived(
		pattern.images.find((image) => image.is_cover)?.full_url ?? pattern.cover?.thumb_url ?? null
	);
</script>

<PhonePageHeader title={pattern.title} backHref={resolve('/')} />

<article class="pattern">
	<header class="head">
		<h1 class="title">{pattern.title}</h1>
		<Button type="secondary" icon={Pencil} href={editHref}>
			{t('detail.edit')}
		</Button>
	</header>
	<span class="cover">
		{#if coverSrc}
			<img src={coverSrc} alt={t('editor.cover.alt', { title: pattern.title })} />
		{:else}
			<ImageIcon size={40} aria-hidden="true" />
		{/if}
	</span>
</article>

<style>
	.pattern {
		display: flex;
		flex-direction: column;
		gap: 20px;
		padding: 16px;
	}

	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
	}

	.title {
		margin: 0;
		overflow-wrap: anywhere;
		color: var(--text);
		font: 700 26px/1.3 var(--font-heading);
	}

	.cover {
		display: flex;
		align-items: center;
		justify-content: center;
		max-width: 720px;
		height: 420px;
		overflow: hidden;
		border-radius: var(--radius-lg);
		background: var(--surface-sunken);
		color: var(--text-muted);
	}

	.cover img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	@media (min-width: 640px) {
		.pattern {
			padding: 28px 32px;
		}
	}

	@media (min-width: 1200px) {
		.pattern {
			padding: 36px 64px;
		}
	}

	@media (max-width: 639px) {
		.cover {
			height: 280px;
		}
	}
</style>
