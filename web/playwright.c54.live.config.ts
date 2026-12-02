import { defineConfig } from '@playwright/test';
import base from './playwright.live.config';
export default defineConfig({
  ...base,
  testMatch: ['reliability-c54-live.spec.ts'],
  testIgnore: [],
  repeatEach: 3,
  timeout: 35000,
  retries: 0,
  reporter: [['line'], ['./reliability/c54/reporter.ts']],
});
