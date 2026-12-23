import { loadEditor } from '#lib/features/editor/load-editor.js';
import type { PageLoad } from './$types';

export const load: PageLoad = (event) => loadEditor(event, 'review');
