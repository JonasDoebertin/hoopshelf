<script lang="ts">
	import type { components } from '#lib/api/schema.js';
	import Checkbox from './Checkbox.svelte';
	import { THUMB_MAX_PX } from './image-size.js';
	import RadioMark from './RadioMark.svelte';

	type Props = {
		title: string;
		detail: string;
		thumbUrl: string | null;
		thumbKind?: components['schemas']['CoverOut']['kind'];
		/** What picks the row; without it the row only informs. */
		control?: 'checkbox' | 'radio';
		/** The group of radio rows this one belongs to. */
		name?: string;
		checked?: boolean;
		onselect?: () => void;
	};

	let {
		title,
		detail,
		thumbUrl,
		thumbKind = 'stitch',
		control,
		name,
		checked = false,
		onselect
	}: Props = $props();
</script>

{#snippet content()}
	<span class="thumb" class:stitch={thumbKind === 'stitch'}>
		{#if thumbUrl}
			<img src={thumbUrl} alt="" loading="lazy" width={THUMB_MAX_PX} height={THUMB_MAX_PX} />
		{/if}
	</span>
	<span class="text">
		<span class="title">{title}</span>
		<span class="detail">{detail}</span>
	</span>
{/snippet}

{#if control}
	<label class="row control" class:checked>
		<input type={control} class="visually-hidden" {name} {checked} onchange={onselect} />
		{#if control === 'checkbox'}<Checkbox {checked} />{:else}<RadioMark {checked} />{/if}
		{@render content()}
	</label>
{:else}
	<div class="row" role="listitem">{@render content()}</div>
{/if}

<style>
	.row {
		position: relative;
		display: flex;
		align-items: center;
		gap: 12px;
		box-sizing: border-box;
		height: 60px;
		padding: 0 10px;
		border-bottom: 1px solid var(--border);
		background: var(--surface);
	}

	.control {
		cursor: pointer;
	}

	.control:hover:not(.checked) {
		background: var(--surface-sunken);
	}

	.checked {
		background: var(--accent-soft);
	}

	.row:has(input:focus-visible) {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}

	.thumb {
		display: flex;
		flex-shrink: 0;
		width: 44px;
		height: 44px;
		overflow: hidden;
		border-radius: var(--radius-sm);
		background: var(--surface-sunken);
	}

	.thumb.stitch {
		padding: 4px;
	}

	.thumb img {
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.text {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.title,
	.detail {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.title {
		color: var(--text);
		font: 600 15px/1.3 var(--font-body);
	}

	.detail {
		color: var(--text-muted);
		font: 400 13px/1.3 var(--font-body);
	}
</style>
