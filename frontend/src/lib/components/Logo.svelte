<script lang="ts">
	import LogoMark from './LogoMark.svelte';

	type Props = {
		size?: 'md' | 'sm';
	};

	let { size = 'md' }: Props = $props();
</script>

<span class="logo {size}">
	<LogoMark />
	<span class="wordmark">Hoopshelf</span>
</span>

<style>
	.logo {
		display: inline-flex;
		align-items: center;
		gap: 10px;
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
