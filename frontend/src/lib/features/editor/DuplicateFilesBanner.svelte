<script lang="ts">
	import type { components } from '#lib/api/schema.js';
	import Banner from '#lib/components/Banner.svelte';
	import PatternLink from '#lib/components/PatternLink.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { patternPath } from '#lib/navigation.js';

	type DuplicateMatch = components['schemas']['DuplicateMatch'];

	type Props = {
		matches: DuplicateMatch[];
		/** The phone names the design in the sentence and links the pattern as a card. */
		phone?: boolean;
	};

	let { matches, phone = false }: Props = $props();

	/** "4 files in “Oak leaf 10x10” are identical to files in your pattern “Herbst Basics”." */
	function phoneSentence(match: DuplicateMatch): string {
		const groups = new Set(match.files.map((file) => file.design_name ?? t('editor.files.other')));
		const params = { count: match.files.length, pattern: match.pattern.title };
		return groups.size === 1
			? t('editor.duplicate.phone', { ...params, design: [...groups][0] })
			: t('editor.duplicate.phoneSpread', params);
	}

	/** "Oak leaf 10x10 in EXP, PES; Other files in DST" */
	function describeFiles(match: DuplicateMatch): string {
		const groups = match.files
			.map((file) => file.design_name ?? t('editor.files.other'))
			.filter((group, index, all) => all.indexOf(group) === index);
		const formatsOf = (group: string) =>
			match.files
				.filter((file) => (file.design_name ?? t('editor.files.other')) === group)
				.flatMap((file) => (file.format ? [file.format] : []));
		return groups
			.map((group) => [group, formatsOf(group)] as const)
			.map(([group, formats]) =>
				formats.length > 0
					? t('editor.duplicate.group', { group, formats: formats.join(', ') })
					: group
			)
			.join('; ');
	}
</script>

{#each matches as match (match.pattern.id)}
	{#if phone}
		<Banner tone="warning">{phoneSentence(match)}</Banner>
		<PatternLink pattern={match.pattern} href={patternPath(match.pattern)} />
	{:else}
		<Banner
			tone="warning"
			actionLabel={t('editor.duplicate.open', { pattern: match.pattern.title })}
			actionHref={patternPath(match.pattern)}
		>
			{t('editor.duplicate.text', {
				count: match.files.length,
				files: describeFiles(match),
				pattern: match.pattern.title
			})}
		</Banner>
	{/if}
{/each}
