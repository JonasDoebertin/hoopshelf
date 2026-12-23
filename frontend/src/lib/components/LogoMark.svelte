<script lang="ts">
	type Props = { size?: number };

	let { size = 32 }: Props = $props();
</script>

<svg class="mark" width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
	<circle class="hoop" cx="16" cy="16" r="14.25" />
	<circle class="stitch" cx="16" cy="16" r="8" />
</svg>

<style>
	.mark {
		flex-shrink: 0;
		fill: none;
	}

	.hoop {
		stroke: var(--accent);
		stroke-width: 3.5;
	}

	.stitch {
		stroke: var(--secondary-strong);
		stroke-width: 2.5;
		stroke-dasharray: 3 2.4;
	}
</style>
