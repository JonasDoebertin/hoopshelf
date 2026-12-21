<script lang="ts">
	import type { components } from '#lib/api/schema.js';
	import Banner from '#lib/components/Banner.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { patternPath } from '#lib/navigation.js';

	type DuplicateMatch = components['schemas']['DuplicateMatch'];

	type Props = {
		matches: DuplicateMatch[];
	};

	let { matches }: Props = $props();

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
{/each}
