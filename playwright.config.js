import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir: './frontend/e2e',
  testMatch: '*.spec.js',
  workers: 1,
  fullyParallel: false,
  timeout: 60_000,
  expect: {timeout: 15_000},
  reporter: [['list']],
  outputDir: 'test-results',
  globalSetup: './scripts/e2e/start.js',
  use: {browserName: 'chromium', headless: true},
});
