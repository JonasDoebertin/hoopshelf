<script lang="ts">
	type Props = {
		format: string;
		preferred?: boolean;
	};

	let { format, preferred = false }: Props = $props();
</script>

<span class="format-pill" class:preferred>{format}</span>

<style>
	.format-pill {
		display: inline-flex;
		flex-shrink: 0;
		align-items: center;
		padding: 3px 8px;
		border-radius: var(--radius-pill);
		background: var(--surface-sunken);
		color: var(--text-muted);
		font: 600 12px/1.25 var(--font-mono);
		text-transform: uppercase;
	}

	.preferred {
		background: var(--accent);
		color: var(--text-inverse);
	}
</style>
