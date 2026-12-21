import { errorMessage } from '#lib/api/errors.js';
import type { UploadErrorBody } from '#lib/api/upload.js';
import { t } from '#lib/i18n/index.svelte.js';

const CODES_WITH_OWN_MESSAGE = new Set([
	'not_a_zip',
	'one_zip_at_a_time',
	'empty_upload',
	'encrypted_zip',
	'damaged_zip',
	'unsafe_path',
	'unsupported_compression',
	'connection_lost'
]);

const CODES_TOO_LARGE_TO_UNPACK = new Set([
	'too_many_files',
	'file_too_large',
	'unpacked_too_large',
	'suspicious_compression'
]);

const CODES_OF_BROKEN_PROCESSING = new Set(['timed_out', 'internal_error']);

export function uploadFailureMessage(failure: UploadErrorBody, patternId: number | null): string {
	const { code, params } = failure;
	if (patternId !== null) return t('upload.failure.stoppedEarly');
	if (code === 'upload_too_large' && typeof params.max_mb === 'number') {
		return t('upload.failure.upload_too_large', { max_mb: params.max_mb });
	}
	if (CODES_WITH_OWN_MESSAGE.has(code)) return t(`upload.failure.${code}`);
	if (CODES_TOO_LARGE_TO_UNPACK.has(code)) return t('upload.failure.tooLargeToUnpack');
	if (CODES_OF_BROKEN_PROCESSING.has(code)) return t('upload.failure.processing');
	return errorMessage({ error: failure });
}
