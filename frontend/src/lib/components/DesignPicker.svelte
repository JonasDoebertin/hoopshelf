<script lang="ts">
	import Folder from '@lucide/svelte/icons/folder';
	import LayoutGrid from '@lucide/svelte/icons/layout-grid';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { DesignPickerProps, PickTarget } from './design-picker.js';
	import Field from './Field.svelte';
	import StitchPreview from './StitchPreview.svelte';

	type Option = {
		target: PickTarget;
		name: string;
		note: string | null;
		warning: boolean;
		thumb: string | null;
		disabled: boolean;
	};

	let {
		title,
		designs,
		nameOf,
		currentDesignId,
		currentEmptiesOut = false,
		forInstruction = false,
		likelyMatchId = null,
		likelyMatchNote = null,
		selecting = false,
		selected,
		focusFilter = true,
		onchoose
	}: DesignPickerProps = $props();

	const id = $props.id();
	const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

	let query = $state('');
	let activeIndex = $state(-1);

	const designOptions = $derived.by((): Option[] => {
		const likely = designs.find((design) => design.id === likelyMatchId);
		const rest = designs
			.filter((design) => design !== likely)
			.sort((a, b) => collator.compare(nameOf(a), nameOf(b)));
		return [...(likely ? [likely] : []), ...rest].map((design) => {
			const current = design.id === currentDesignId;
			const currentNote = currentEmptiesOut ? t('picker.currentEmpty') : t('editor.move.current');
			return {
				target: design.id,
				name: nameOf(design),
				note: current ? currentNote : design === likely ? likelyMatchNote : null,
				warning: design === likely && !current,
				thumb: design.thumb_url,
				disabled: current
			};
		});
	});

	/** A name she typed in full comes first, ahead of the pinned likely match. */
	const options = $derived.by((): Option[] => {
		const needle = query.trim().toLocaleLowerCase();
		const isExact = (option: Option) =>
			needle !== '' && !option.disabled && option.name.toLocaleLowerCase() === needle;
		const matching = designOptions.filter((option) =>
			option.name.toLocaleLowerCase().includes(needle)
		);
		matching.sort((a, b) => Number(isExact(b)) - Number(isExact(a)));
		if (currentDesignId === null) return matching;
		return [
			...matching,
			{
				target: 'other',
				name: forInstruction ? t('picker.wholePattern') : t('editor.files.other'),
				note: forInstruction ? t('picker.wholePatternNote') : t('picker.otherNote'),
				warning: false,
				thumb: null,
				disabled: false
			}
		];
	});

	const OutsideIcon = $derived(forInstruction ? LayoutGrid : Folder);
	const firstEnabled = $derived(options.findIndex((option) => !option.disabled));
	const selectedIndex = $derived(options.findIndex((option) => option.target === selected));
	const shownActive = $derived(
		selecting
			? selectedIndex
			: options[activeIndex] && !options[activeIndex].disabled
				? activeIndex
				: firstEnabled
	);

	function optionId(index: number): string {
		return `${id}-option-${index}`;
	}

	function move(step: 1 | -1) {
		const count = options.length;
		if (count === 0) return;
		let index = shownActive === -1 && step === -1 ? 0 : shownActive;
		for (let tries = 0; tries < count; tries += 1) {
			index = (index + step + count) % count;
			if (!options[index].disabled) break;
		}
		if (options[index].disabled) return;
		if (selecting) onchoose(options[index].target);
		else activeIndex = index;
		document.getElementById(optionId(index))?.scrollIntoView({ block: 'nearest' });
	}

	function onkeydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
			event.preventDefault();
			move(event.key === 'ArrowDown' ? 1 : -1);
		} else if (event.key === 'Enter') {
			event.preventDefault();
			const option = options[shownActive];
			if (option && !option.disabled) onchoose(option.target);
		}
	}

	function onfilter() {
		activeIndex = -1;
	}
</script>

<div class="design-picker">
	<p class="title" id="{id}-title">{title}</p>
	<Field
		kind="search"
		label={t('picker.filter')}
		placeholder={t('designs.filterPlaceholder')}
		bind:value={query}
		role="combobox"
		autocomplete="off"
		aria-expanded="true"
		aria-controls="{id}-options"
		aria-activedescendant={shownActive === -1 ? undefined : optionId(shownActive)}
		data-initial-focus={focusFilter ? true : undefined}
		oninput={onfilter}
		{onkeydown}
	/>
	<ul class="options" id="{id}-options" role="listbox" aria-labelledby="{id}-title">
		{#each options as option, index (option.target)}
			<li
				id={optionId(index)}
				class="option"
				class:active={index === shownActive}
				role="option"
				aria-selected={index === shownActive}
				aria-disabled={option.disabled}
				onclick={() => !option.disabled && onchoose(option.target)}
				onpointermove={() => {
					if (!option.disabled && !selecting) activeIndex = index;
				}}
				onkeydown={() => undefined}
			>
				{#if option.target === 'other'}
					<span class="outside"><OutsideIcon size={16} aria-hidden="true" /></span>
				{:else}
					<StitchPreview src={option.thumb} size={32} variant="sunken" />
				{/if}
				<span class="text">
					<span class="name">{option.name}</span>
					{#if option.note}
						<span class="note" class:warning={option.warning}>{option.note}</span>
					{/if}
				</span>
			</li>
		{:else}
			<li class="empty" role="presentation">{t('picker.none')}</li>
		{/each}
	</ul>
</div>

<style>
	.design-picker {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
		min-height: 0;
	}

	.title {
		margin: 0 0 4px;
		overflow-wrap: anywhere;
		color: var(--text-muted);
		font: 600 13px/1.3 var(--font-body);
	}

	.options {
		display: flex;
		flex-direction: column;
		gap: 2px;
		flex: 1 1 auto;
		min-height: 0;
		max-height: var(--picker-list-max-height, none);
		margin: 4px 0 0;
		padding: 0;
		overflow-y: auto;
		list-style: none;
	}

	.option {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		gap: 10px;
		min-height: 48px;
		padding: 0 8px;
		border-radius: 8px;
		color: var(--text);
		cursor: pointer;
	}

	.option.active {
		background: var(--accent-soft);
	}

	.option[aria-disabled='true'] {
		cursor: default;
		opacity: 0.55;
	}

	.outside {
		display: flex;
		flex-shrink: 0;
		align-items: center;
		justify-content: center;
		width: 32px;
		height: 32px;
		border-radius: 6px;
		background: var(--surface-sunken);
		color: var(--text-muted);
	}

	.text {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	.name {
		overflow: hidden;
		font: 500 14px/1.3 var(--font-body);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.active .name {
		color: var(--accent-ink);
		font-weight: 700;
	}

	.note {
		color: var(--text-muted);
		font: 400 12px/1.3 var(--font-body);
	}

	.note.warning {
		color: var(--warning);
	}

	.empty {
		padding: 12px 8px;
		color: var(--text-muted);
		font: 400 14px/1.4 var(--font-body);
	}
</style>
