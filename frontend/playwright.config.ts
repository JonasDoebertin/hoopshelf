import { defineConfig } from '@playwright/test';

const openBaseURL = 'http://127.0.0.1:8099';
const passwordBaseURL = 'http://127.0.0.1:8097';
const signInSpec = /sign-in\.spec\.ts$/;

export default defineConfig({
	testDir: 'e2e',
	workers: 1,
	projects: [
		{
			name: 'phone',
			testIgnore: signInSpec,
			use: { baseURL: openBaseURL, viewport: { width: 390, height: 844 } }
		},
		{
			name: 'tablet',
			testIgnore: signInSpec,
			use: { baseURL: openBaseURL, viewport: { width: 834, height: 1194 } }
		},
		{
			name: 'laptop',
			testIgnore: signInSpec,
			use: { baseURL: openBaseURL, viewport: { width: 1440, height: 1024 } }
		},
		{
			name: 'password',
			testMatch: signInSpec,
			use: { baseURL: passwordBaseURL, viewport: { width: 390, height: 844 } },
			webServer: {
				command: '../scripts/e2e-server.sh 8097',
				url: `${passwordBaseURL}/api/health`,
				env: { HOOPSHELF_PASSWORD: 'test-password' },
				reuseExistingServer: false
			}
		}
	],
	webServer: {
		command: '../scripts/e2e-server.sh 8099',
		url: `${openBaseURL}/api/health`,
		env: { HOOPSHELF_PASSWORD: '' },
		reuseExistingServer: false
	}
});
