<script lang="ts">
	import ArrowRightLeft from '@lucide/svelte/icons/arrow-right-left';
	import Download from '@lucide/svelte/icons/download';
	import FolderInput from '@lucide/svelte/icons/folder-input';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import Upload from '@lucide/svelte/icons/upload';
	import ActionMenu from '#lib/components/ActionMenu.svelte';
	import Badge from '#lib/components/Badge.svelte';
	import Banner from '#lib/components/Banner.svelte';
	import BottomSheet from '#lib/components/BottomSheet.svelte';
	import Button from '#lib/components/Button.svelte';
	import Checkbox from '#lib/components/Checkbox.svelte';
	import ChoiceRow from '#lib/components/ChoiceRow.svelte';
	import Dialog from '#lib/components/Dialog.svelte';
	import DialogList from '#lib/components/DialogList.svelte';
	import DialogListRow from '#lib/components/DialogListRow.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import Field from '#lib/components/Field.svelte';
	import FormatPill from '#lib/components/FormatPill.svelte';
	import IconButton from '#lib/components/IconButton.svelte';
	import Logo from '#lib/components/Logo.svelte';
	import SkeletonCard from '#lib/components/SkeletonCard.svelte';
	import TagChip from '#lib/components/TagChip.svelte';
	import Textarea from '#lib/components/Textarea.svelte';
	import Toast from '#lib/components/Toast.svelte';
	import Toggle from '#lib/components/Toggle.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { toasts } from '#lib/stores/toasts.svelte.js';

	const buttonTypes = [
		['primary', 'Primary'],
		['secondary', 'Secondary'],
		['ghost', 'Ghost'],
		['danger', 'Delete']
	] as const;

	const menuItems = [
		{ label: 'Rename design', icon: Pencil, onselect: () => toasts.show('Rename design') },
		{ label: 'Move to design…', icon: ArrowRightLeft, onselect: () => toasts.show('Move') },
		{ label: 'Move to other files', icon: FolderInput, onselect: () => toasts.show('Move') },
		{ label: 'Download file', icon: Download, onselect: () => toasts.show('Download') },
		{
			label: 'Delete file',
			icon: Trash2,
			tone: 'danger' as const,
			onselect: () => toasts.show('Delete')
		}
	];

	const splitChoices = ['One pattern per motif', 'One pattern per design'];
	const motifs = ['Eiche', 'Ahorn', 'Birke'];

	let splitChoice = $state(splitChoices[0]);
	let pickedMotifs = $state(['Ahorn']);
	let tags = $state(['in-the-hoop']);
	let notifications = $state(false);
	let suggestions = $state(true);
	let dialogOpen = $state(false);
	let sheetOpen = $state(false);
	let promptOpen = $state(false);
	let saving = $state(true);
	const deleteText =
		'The pattern, its 2 designs, 9 files and the original ZIP are deleted. This can’t be undone.';
</script>

<svelte:head>
	<title>Component Library · Hoopshelf</title>
</svelte:head>

<main class="library">
	<h1 class="type-display">Component Library</h1>

	<section>
		<h2 class="type-h2">Brand &amp; Buttons</h2>
		<div class="row">
			<Logo />
			<div class="frame column">
				<div class="row">
					{#each buttonTypes as [type, label] (type)}
						<Button {type}>{label}</Button>
					{/each}
				</div>
				<div class="row">
					{#each buttonTypes as [type, label] (type)}
						<Button {type} size="sm">{label}</Button>
					{/each}
				</div>
			</div>
			<Button loading={saving} onclick={() => (saving = !saving)}>Saving…</Button>
			<IconButton icon={Download} label="Download file" />
			<IconButton icon={Upload} label="Upload" variant="accent" />
			<IconButton icon={Pencil} label="Rename design" variant="plain" size={36} tone="muted" />
		</div>
	</section>

	<section>
		<h2 class="type-h2">Badges &amp; Chips</h2>
		<div class="row">
			<div class="frame row">
				<Badge>Seasons</Badge>
				<Badge tone="accent">EXP</Badge>
				<Badge tone="review">To review</Badge>
				<Badge tone="success">Saved</Badge>
				<Badge tone="warning">Duplicate files</Badge>
				<Badge tone="danger">Failed</Badge>
				<Badge tone="info">AI suggestion</Badge>
			</div>
			{#each tags as tag (tag)}
				<TagChip label={tag} onremove={() => (tags = tags.filter((other) => other !== tag))} />
			{/each}
			<TagChip label="towel" />
			<div class="frame row">
				<FormatPill format="PES" />
				<FormatPill format="EXP" preferred />
			</div>
		</div>
	</section>

	<section>
		<h2 class="type-h2">Form Fields</h2>
		<div class="row top">
			<div class="column fields">
				<Field label="Title" value="Autumn Leaves Set" />
				<Field label="Search" kind="search" placeholder="Search patterns, tags, PDFs…" />
				<Field label="Password" kind="password" value="secret-pass" />
				<Field
					label="Password"
					kind="password"
					locked
					value="Set by HOOPSHELF_PASSWORD"
					hint="Locked: this password comes from the Docker environment."
				/>
				<Field label="Title" error="Enter a title." />
				<Textarea
					label="Notes"
					value="Stitch the 13x18 leaves on tea towels. Use tear-away stabiliser."
				/>
			</div>
			<div class="column fields">
				<Textarea
					label="Extra request parameters (JSON)"
					monospace
					value={'{\n  "temperature": 0.2,\n  "max_tokens": 300\n}'}
				/>
				<Toggle label="Notifications" bind:checked={notifications} />
				<Toggle label="AI suggestions" bind:checked={suggestions} />
				<div class="frame row">
					<Toggle label="Off" hideLabel checked={false} />
					<Toggle label="On" hideLabel checked />
				</div>
			</div>
		</div>
	</section>

	<section>
		<h2 class="type-h2">Feedback &amp; Overlays</h2>
		<div class="row top">
			<div class="column banners">
				<Banner tone="info">
					Your AI service suggested a title, a category and tags. Accept the ones you want.
				</Banner>
				<Banner tone="warning" actionLabel="Open pattern" onaction={() => toasts.show('Open')}>
					4 embroidery files also appear in “Autumn Leaves Set”.
				</Banner>
				<Banner tone="danger">This ZIP could not be opened. It may be damaged.</Banner>
				<Banner tone="success">Pattern saved to your library.</Banner>
				<div>
					<Toast text="Autumn-Leaves-Set_EXP.zip · 6 files" />
				</div>
			</div>
			<div class="column">
				<Button type="danger" icon={Trash2} onclick={() => (dialogOpen = true)}>Open dialog</Button>
				<Button type="secondary" onclick={() => (sheetOpen = true)}>Open bottom sheet</Button>
				<Button type="secondary" onclick={() => (promptOpen = true)}>Open confirm prompt</Button>
				<Button
					type="ghost"
					onclick={() =>
						toasts.show('Downloading Autumn-Leaves-Set_EXP.zip · 6 files', {
							tone: 'download',
							action: { label: 'Undo', run: () => undefined }
						})}
				>
					Show toast
				</Button>
			</div>
			<ActionMenu label="File actions" items={menuItems} triggerVariant="outlined" align="start" />
		</div>
	</section>

	<section>
		<h2 class="type-h2">Split and merge</h2>
		<div class="row top">
			<div class="row">
				<Checkbox checked={false} />
				<Checkbox checked />
			</div>
			<div class="column fields" role="radiogroup" aria-label="How to split">
				{#each splitChoices as label (label)}
					<ChoiceRow
						name="split"
						{label}
						detail="3 patterns"
						selected={label === splitChoice}
						onselect={() => (splitChoice = label)}
					/>
				{/each}
			</div>
			<div class="column fields">
				<DialogList
					heading="Designs to take out"
					count="· {pickedMotifs.length} of {motifs.length}"
					role="group"
				>
					{#each motifs as motif (motif)}
						<DialogListRow
							control="checkbox"
							title={motif}
							detail="2 designs"
							thumbUrl={null}
							checked={pickedMotifs.includes(motif)}
							onselect={() =>
								(pickedMotifs = pickedMotifs.includes(motif)
									? pickedMotifs.filter((other) => other !== motif)
									: [...pickedMotifs, motif])}
						/>
					{/each}
				</DialogList>
			</div>
		</div>
	</section>

	<section>
		<h2 class="type-h2">States</h2>
		<div class="row top">
			<EmptyState
				title="No patterns yet"
				text="Upload a pattern ZIP from a shop. Hoopshelf sorts the files and draws a preview of each design."
			>
				<Button icon={Upload}>Upload your first pattern</Button>
			</EmptyState>
			<div class="skeleton">
				<SkeletonCard />
			</div>
		</div>
	</section>
</main>

<Dialog
	bind:open={dialogOpen}
	title="Delete “Christmas Gnome”?"
	text={deleteText}
	confirmLabel="Delete pattern"
	tone="danger"
	onconfirm={() => (dialogOpen = false)}
/>

<BottomSheet
	bind:open={sheetOpen}
	title="Sheet title"
	text="Supporting text for this action."
	onconfirm={() => (sheetOpen = false)}
/>

<ConfirmPrompt
	bind:open={promptOpen}
	title="Delete “Autumn Leaves Set”?"
	text="The pattern, its 6 designs, 27 files and the original ZIP are deleted. This can’t be undone."
	confirmLabel="Delete pattern"
	tone="danger"
	onconfirm={() => (promptOpen = false)}
/>

<style>
	.library {
		display: flex;
		flex-direction: column;
		gap: 48px;
		max-width: 1600px;
		padding: 64px;
	}

	h1,
	h2 {
		margin: 0;
	}

	section {
		display: flex;
		flex-direction: column;
		gap: 20px;
	}

	.row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 24px;
	}

	.row.top {
		align-items: flex-start;
	}

	.column {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 20px;
	}

	.frame {
		gap: 12px;
		padding: 16px;
		border: 1px solid var(--border);
		border-radius: var(--radius-md);
	}

	.frame.column {
		gap: 12px;
	}

	.fields {
		align-items: stretch;
		width: 360px;
	}

	.banners {
		align-items: stretch;
		gap: 10px;
		width: 420px;
	}

	.skeleton {
		width: 272px;
	}

	@media (max-width: 639px) {
		.library {
			padding: 24px 16px;
		}

		.fields,
		.banners {
			width: 100%;
		}
	}
</style>
