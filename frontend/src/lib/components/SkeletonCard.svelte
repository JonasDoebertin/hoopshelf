<div class="skeleton-card" aria-hidden="true">
	<div class="cover"></div>
	<div class="body">
		<span class="line title"></span>
		<span class="line meta"></span>
		<span class="line badge"></span>
	</div>
</div>

<style>
	.skeleton-card {
		container-type: inline-size;
		display: flex;
		flex-direction: column;
		overflow: hidden;
		width: 100%;
		border: 1px solid var(--border);
		border-radius: var(--radius-lg);
		background: var(--surface);
	}

	.cover,
	.line {
		background: var(--surface-sunken);
		animation: pulse 1600ms ease-in-out infinite;
	}

	.cover {
		height: 204px;
	}

	.body {
		display: flex;
		flex-direction: column;
		gap: 10px;
		padding: 16px;
	}

	.line {
		display: block;
		max-width: 100%;
		border-radius: 6px;
	}

	.title {
		width: 180px;
		height: 16px;
	}

	.meta {
		width: 120px;
		height: 12px;
	}

	.badge {
		width: 60px;
		height: 20px;
	}

	@container (max-width: 280px) {
		.cover {
			height: 180px;
		}
	}

	@container (max-width: 220px) {
		.cover {
			height: 132px;
		}

		.body {
			padding: 10px 12px 12px;
		}
	}

	@keyframes pulse {
		50% {
			opacity: 0.55;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.cover,
		.line {
			animation: none;
		}
	}
</style>
