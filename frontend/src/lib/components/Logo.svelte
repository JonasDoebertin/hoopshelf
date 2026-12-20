<script lang="ts">
	type Props = {
		size?: 'md' | 'sm';
	};

	let { size = 'md' }: Props = $props();
</script>

<span class="logo {size}">
	<svg class="mark" width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
		<circle class="hoop" cx="16" cy="16" r="14.25" />
		<circle class="stitch" cx="16" cy="16" r="8" />
	</svg>
	<span class="wordmark">Hoopshelf</span>
</span>

<style>
	.logo {
		display: inline-flex;
		align-items: center;
		gap: 10px;
	}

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

	.wordmark {
		color: var(--text);
		font: 700 22px/1.2 var(--font-heading);
		letter-spacing: -0.4px;
	}

	.sm .wordmark {
		font-size: 20px;
	}
</style>
