import { api } from './client.js';
import { dataOrFailure } from './failure.js';
import type { components } from './schema.js';

export type About = components['schemas']['AboutOut'];
export type UpdateStatus = components['schemas']['UpdateStatusOut'];
export type Licenses = components['schemas']['LicenseListOut'];
export type LicenseDetail = components['schemas']['LicenseTextOut'];

export function getAbout(fetch: typeof globalThis.fetch): Promise<About> {
	return dataOrFailure(api.GET('/api/about', { fetch }));
}

/** `refresh` asks GitHub again instead of answering from the last check. */
export function getUpdateStatus({
	refresh = false
}: { refresh?: boolean } = {}): Promise<UpdateStatus> {
	return dataOrFailure(api.GET('/api/about/update', { params: { query: { refresh } } }));
}

export function listLicenses(fetch: typeof globalThis.fetch): Promise<Licenses> {
	return dataOrFailure(api.GET('/api/about/licenses', { fetch }));
}

export function getLicense(
	fetch: typeof globalThis.fetch,
	licenseId: number
): Promise<LicenseDetail> {
	return dataOrFailure(
		api.GET('/api/about/licenses/{license_id}', {
			params: { path: { license_id: licenseId } },
			fetch
		})
	);
}
