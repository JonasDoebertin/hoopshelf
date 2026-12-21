<script lang="ts">
	import type { components } from '#lib/api/schema.js';
	import Banner from '#lib/components/Banner.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import { needsLookSentence } from './design-status.js';

	type DesignOut = components['schemas']['DesignOut'];

	type Props = {
		designs: DesignOut[];
		needsLookCount: number;
		nameOf: (design: DesignOut) => string;
		/** Filters the list down to the designs that need a look. */
		onshow?: () => void;
	};

	let { designs, needsLookCount, nameOf, onshow }: Props = $props();
</script>

<Banner tone="warning" actionLabel={onshow ? t('needsLook.show') : undefined} onaction={onshow}>
	{needsLookSentence(designs, needsLookCount, nameOf)}
</Banner>
