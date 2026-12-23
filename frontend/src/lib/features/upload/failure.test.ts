import { describe, expect, it } from 'vitest';
import { uploadFailureMessage } from './failure.js';

describe('uploadFailureMessage', () => {
	it('names the size limit of a refused upload', () => {
		expect(uploadFailureMessage({ code: 'upload_too_large', params: { max_mb: 500 } }, null)).toBe(
			'This ZIP is larger than 500 MB.'
		);
	});

	it('does not name the damaged file', () => {
		expect(uploadFailureMessage({ code: 'damaged_zip', params: { name: 'a.pes' } }, null)).toBe(
			'This ZIP is damaged and can’t be unpacked.'
		);
	});

	it.each(['too_many_files', 'file_too_large', 'unpacked_too_large', 'suspicious_compression'])(
		'treats %s as too large to unpack',
		(code) => {
			expect(uploadFailureMessage({ code, params: {} }, null)).toBe(
				'This ZIP is too large to unpack safely. Nothing was added.'
			);
		}
	);

	it('says nothing was added when processing broke before a pattern existed', () => {
		expect(uploadFailureMessage({ code: 'timed_out', params: {} }, null)).toBe(
			'Something went wrong while processing this ZIP. Nothing was added.'
		);
	});

	it('points to the review list when a pattern exists', () => {
		expect(uploadFailureMessage({ code: 'internal_error', params: {} }, 4)).toBe(
			'Processing stopped early. The pattern is under To review; some previews may be missing.'
		);
	});

	it('explains a lost connection and an unpackable compression', () => {
		expect(uploadFailureMessage({ code: 'connection_lost', params: {} }, null)).toBe(
			'The upload was interrupted. Try again.'
		);
		expect(
			uploadFailureMessage({ code: 'unsupported_compression', params: { method: 14 } }, null)
		).toBe('This ZIP uses a compression method Hoopshelf can’t unpack.');
	});

	it('falls back to the general error text for other codes', () => {
		expect(uploadFailureMessage({ code: 'missing_request_header', params: {} }, null)).toBe(
			'The request was rejected. Reload the page and try again.'
		);
	});
});
