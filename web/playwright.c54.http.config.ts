import { defineConfig } from '@playwright/test';
import base from './playwright.http.config';
export default defineConfig({
  ...base,
  testMatch: ['reliability-c54-http.spec.ts', 'reliability-c54-followup.spec.ts'],
  testIgnore: [],
  repeatEach: 3,
  timeout: 25000,
  retries: 0,
  reporter: [['line'], ['./reliability/c54/reporter.ts']],
});
