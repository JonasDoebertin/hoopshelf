import { loadLibrary } from '#lib/features/library/loadLibrary.js';
import type { PageLoad } from './$types';

export const load: PageLoad = (event) => loadLibrary(event, { status: 'to_review' });
