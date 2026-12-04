import { defineConfig } from '@playwright/test';
import base from './playwright.config';

// Keep synthetic API runs isolated when a local service already owns the default port.
const apiPort = process.env.CLUBOPS_TEST_API_PORT ?? '8001';
if (!/^\d{4,5}$/.test(apiPort) || Number(apiPort) < 1000 || Number(apiPort) > 65535)
  throw new Error('CLUBOPS_TEST_API_PORT must be a port from 1000 to 65535.');
const apiUrl = `http://127.0.0.1:${apiPort}`;
const webPort = process.env.CLUBOPS_TEST_WEB_PORT ?? '5175';
if (!/^\d{4,5}$/.test(webPort) || Number(webPort) < 1000 || Number(webPort) > 65535)
  throw new Error('CLUBOPS_TEST_WEB_PORT must be a port from 1000 to 65535.');

export default defineConfig({
  ...base,
  testIgnore: [],
  testMatch: [
    'original-documents.spec.ts',
    'club-branding-live.spec.ts',
    'live-api.spec.ts',
    'local-login.spec.ts',
    'setup-live.spec.ts',
    'handover-interview-live.spec.ts',
    'reliability-c54-live.spec.ts',
    'turnover-live.spec.ts',
    'admin-live.spec.ts',
  ],
  // One test at a time: both browsers share this temporary, synthetic API store.
  fullyParallel: false,
  workers: 1,
  use: { ...base.use, baseURL: `http://127.0.0.1:${webPort}` },
  webServer: [
    {
      command: `uv run uvicorn tests.live_web_api:build --factory --host 127.0.0.1 --port ${apiPort}`,
      cwd: '..',
      url: `${apiUrl}/api/docs`,
      reuseExistingServer: false,
    },
    {
      command: `npm run dev -- --port ${webPort} --strictPort`,
      url: `http://127.0.0.1:${webPort}`,
      env: {
        VITE_API_MODE: 'http',
        VITE_API_BASE: '/api',
        VITE_DEV_LOGIN: '1',
        CLUBOPS_API_PROXY: apiUrl,
      },
      reuseExistingServer: false,
    },
  ],
});
