import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  testIgnore: [
    'admin-live.spec.ts',
    'club-branding-live.spec.ts',
    'planless-event.spec.ts',
    'reliability-c54-http.spec.ts',
    'reliability-c54-followup.spec.ts',
    'reliability-c54-live.spec.ts',
    'contracts.spec.ts',
    'handover-reference-http.spec.ts',
    'google-connections.spec.ts',
    'role-learning.spec.ts',
    'club-features.spec.ts',
    'role-management.spec.ts',
    'session-http.spec.ts',
    'inbox-actions.spec.ts',
    'restore-http.spec.ts',
    'live-api.spec.ts',
    'handover-interview-live.spec.ts',
    'original-documents.spec.ts',
    'local-login.spec.ts',
    'setup-live.spec.ts',
    'turnover-live.spec.ts',
    'routing.spec.ts',
    'demo-rehearsal.spec.ts',
    'planner-questions.spec.ts',
    'ux-audit-http.spec.ts',
    'knowledge-motion.spec.ts',
    'osa-filler-http.spec.ts',
  ],
  fullyParallel: true,
  workers: 2,
  timeout: 35_000,
  use: {
    baseURL: 'http://127.0.0.1:5173',
    channel:
      process.env.PLAYWRIGHT_CHANNEL === 'bundled'
        ? undefined
        : (process.env.PLAYWRIGHT_CHANNEL ?? 'chrome'),
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1440, height: 1000 } } },
    {
      name: 'phone',
      use: {
        ...devices['iPhone 13'],
        defaultBrowserType: 'chromium',
        viewport: { width: 375, height: 812 },
      },
    },
  ],
  webServer: {
    command: 'node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort',
    url: 'http://127.0.0.1:5173',
    reuseExistingServer: !process.env.CI,
  },
});
