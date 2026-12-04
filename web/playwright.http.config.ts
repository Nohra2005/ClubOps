import { defineConfig } from '@playwright/test';
import base from './playwright.config';

export default defineConfig({
  ...base,
  testIgnore: [],
  testMatch: [
    'contracts.spec.ts',
    'handover-reference-http.spec.ts',
    'reliability-c54-http.spec.ts',
    'reliability-c54-followup.spec.ts',
    'google-connections.spec.ts',
    'role-learning.spec.ts',
    'club-features.spec.ts',
    'role-management.spec.ts',
    'demo-rehearsal.spec.ts',
    'session-http.spec.ts',
    'inbox-actions.spec.ts',
    'restore-http.spec.ts',
    'planner-questions.spec.ts',
    'ux-audit-http.spec.ts',
    'knowledge-motion.spec.ts',
    'planless-event.spec.ts',
    'osa-filler-http.spec.ts',
  ],
  use: { ...base.use, baseURL: 'http://127.0.0.1:5174', serviceWorkers: 'block' },
  webServer: {
    command: 'node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5174 --strictPort',
    url: 'http://127.0.0.1:5174',
    env: {
      VITE_API_MODE: 'http',
      VITE_API_BASE: '/api',
      VITE_GOOGLE_CLIENT_ID: 'synthetic.apps.googleusercontent.com',
    },
    reuseExistingServer: false,
  },
});
