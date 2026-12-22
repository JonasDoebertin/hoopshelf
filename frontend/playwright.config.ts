import { defineConfig } from '@playwright/test';
import type { TestOptions } from './e2e/fixtures';

const openBaseURL = 'http://127.0.0.1:8099';
const passwordBaseURL = 'http://127.0.0.1:8097';
const signInSpec = /sign-in\.spec\.ts$/;
const password = 'test-password';
const stopServerAndRemoveItsData = { signal: 'SIGTERM', timeout: 10_000 } as const;
const onCI = Boolean(process.env.CI);

export default defineConfig<TestOptions>({
	testDir: 'e2e',
	workers: 1,
	reporter: onCI ? [['list'], ['html', { open: 'never' }]] : 'list',
	use: { trace: onCI ? 'retain-on-failure' : 'off' },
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
			use: { baseURL: passwordBaseURL, viewport: { width: 390, height: 844 }, password },
			webServer: {
				command: '../scripts/e2e-server.sh 8097',
				url: `${passwordBaseURL}/api/health`,
				env: { HOOPSHELF_PASSWORD: password },
				reuseExistingServer: false,
				gracefulShutdown: stopServerAndRemoveItsData
			}
		}
	],
	webServer: {
		command: '../scripts/e2e-server.sh 8099',
		url: `${openBaseURL}/api/health`,
		env: { HOOPSHELF_PASSWORD: '' },
		reuseExistingServer: false,
		gracefulShutdown: stopServerAndRemoveItsData
	}
});
