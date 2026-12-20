import { defineConfig } from '@playwright/test';

const baseURL = 'http://127.0.0.1:8099';

export default defineConfig({
	testDir: 'e2e',
	use: { baseURL },
	webServer: {
		command: '../scripts/e2e-server.sh',
		url: `${baseURL}/api/health`,
		reuseExistingServer: false
	}
});
