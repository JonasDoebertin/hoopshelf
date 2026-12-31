<script lang="ts">
	import { untrack } from 'svelte';
	import { FILE_STEM_MAX_LENGTH } from '#lib/api/editing.js';
	import type { components } from '#lib/api/schema.js';
	import Field from '#lib/components/Field.svelte';
	import ConfirmPrompt from '#lib/features/ConfirmPrompt.svelte';
	import { t } from '#lib/i18n/index.svelte.js';
	import type { Editor } from '#lib/stores/editor.svelte.js';
	import { splitFileName } from './file-name.js';

	type Props = {
		editor: Editor;
		file: components['schemas']['FileOut'];
		onclose: () => void;
	};

	let { editor, file, onclose }: Props = $props();

	const { stem, extension } = untrack(() => splitFileName(file.name));
	let name = $state(stem);
	let error = $state('');
	let renaming = $state(false);
	let field = $state<HTMLInputElement>();

	async function rename(event?: SubmitEvent) {
		event?.preventDefault();
		if (renaming) return;
		if (name.trim() === '') {
			refuse(t('error.file_name_missing'));
			return;
		}
		renaming = true;
		try {
			const failure = await editor.renameFile(file.id, name);
			if (failure) refuse(failure.error);
			else onclose();
		} finally {
			renaming = false;
		}
	}

	function refuse(reason: string) {
		error = reason;
		field?.focus();
	}
</script>

<ConfirmPrompt
	open
	title={t('editor.renameFile.title')}
	confirmLabel={t('editor.renameFile.confirm')}
	confirming={renaming}
	onconfirm={() => void rename()}
	oncancel={onclose}
>
	<form onsubmit={rename}>
		<Field
			bind:element={field}
			label={t('editor.renameFile.name')}
			bind:value={name}
			suffix={extension}
			{error}
			maxlength={FILE_STEM_MAX_LENGTH}
			autocomplete="off"
			autocapitalize="off"
			spellcheck="false"
			enterkeyhint="done"
			data-initial-focus
			oninput={() => (error = '')}
		/>
	</form>
</ConfirmPrompt>
