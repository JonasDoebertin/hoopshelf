<!--
	Stands in for a pattern page while its data loads. It covers the page she is leaving instead of
	replacing it, so that page keeps its scroll position for the way back. On the phone it leaves the
	header and the tab bar free while that page shows them, so she can always leave a load that hangs.
-->
<script lang="ts">
	type Props = {
		/** The page she is leaving shows the phone header, which stays free. */
		withHeader: boolean;
		/** The page she is leaving shows the phone tab bar, which stays free. */
		withTabBar: boolean;
	};

	let { withHeader, withTabBar }: Props = $props();
</script>

<div
	class="pattern-page-skeleton"
	class:with-header={withHeader}
	class:with-tab-bar={withTabBar}
	aria-hidden="true"
	data-testid="pattern-page-skeleton"
>
	<div class="page">
		<span class="block crumb"></span>
		<div class="hero">
			<span class="block preview"></span>
			<div class="info">
				<span class="block title"></span>
				<span class="block meta"></span>
				<span class="block button"></span>
				<span class="block line"></span>
				<span class="block line short"></span>
			</div>
		</div>
	</div>
</div>

<style>
	.pattern-page-skeleton {
		position: fixed;
		inset: 0;
		z-index: 11;
		overflow: hidden;
		background: var(--bg);
	}

	.with-header {
		top: 60px;
	}

	.with-tab-bar {
		bottom: calc(84px + env(safe-area-inset-bottom));
	}

	.block {
		display: block;
		max-width: 100%;
		border-radius: 6px;
		background: var(--surface-sunken);
	}

	.page {
		display: flex;
		flex-direction: column;
		gap: 24px;
	}

	.crumb {
		display: none;
	}

	.hero {
		display: flex;
		flex-direction: column;
		gap: 20px;
	}

	.preview {
		aspect-ratio: 4 / 3;
		border-radius: 0;
	}

	.info {
		display: flex;
		flex-direction: column;
		gap: 14px;
		padding: 0 16px;
	}

	.title {
		width: 220px;
		height: 28px;
	}

	.meta {
		width: 180px;
		height: 14px;
	}

	.button {
		height: 48px;
		border-radius: var(--radius-md);
	}

	.line {
		height: 14px;
	}

	.short {
		width: 60%;
	}

	@keyframes pulse {
		50% {
			opacity: 0.55;
		}
	}

	@media (prefers-reduced-motion: no-preference) {
		.block {
			animation: pulse 1600ms ease-in-out infinite;
		}
	}

	@media (min-width: 640px) {
		.pattern-page-skeleton {
			inset: 0;
			z-index: 9;
			padding-top: 72px;
		}

		.page {
			padding: 20px 32px 48px;
		}

		.crumb {
			display: block;
			width: 120px;
			height: 14px;
		}

		.preview {
			border-radius: var(--radius-lg);
		}

		.info {
			padding: 0;
		}

		.title {
			width: 360px;
			height: 40px;
		}

		.button {
			width: 280px;
		}
	}

	@media (min-width: 1200px) {
		.page {
			padding: 24px 64px 64px;
		}

		.hero {
			display: grid;
			grid-template-columns: minmax(0, 640fr) minmax(0, 624fr);
			align-items: start;
			gap: 48px;
		}
	}
</style>
