import { defineConfig } from '@playwright/test';

const baseURL = 'http://127.0.0.1:8099';

export default defineConfig({
	testDir: 'e2e',
	workers: 1,
	use: { baseURL },
	projects: [
		{ name: 'phone', use: { viewport: { width: 390, height: 844 } } },
		{ name: 'tablet', use: { viewport: { width: 834, height: 1194 } } },
		{ name: 'laptop', use: { viewport: { width: 1440, height: 1024 } } }
	],
	webServer: {
		command: '../scripts/e2e-server.sh',
		url: `${baseURL}/api/health`,
		reuseExistingServer: false
	}
});
