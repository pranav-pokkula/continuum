import { defineConfig } from '@playwright/test';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

const virtualenv = resolve('../backend/.venv/bin/python');
const python = process.env.CONTINUUM_PYTHON ?? (existsSync(virtualenv) ? virtualenv : 'python3');
const modes = ['static', 'local'] as const;
const ports = { static: 18874, local: 18875 };
const address = (mode: typeof modes[number]) => 'http://127.0.0.1:' + ports[mode];

export default defineConfig({
  testDir: './tests',
  outputDir: '../build/browser-tests',
  workers: 1,
  fullyParallel: false,
  reporter: 'list',
  use: {
    browserName: 'chromium',
    channel: process.env.CONTINUUM_BROWSER_CHANNEL || undefined,
    viewport: { width: 1600, height: 900 },
    screenshot: 'only-on-failure',
    reducedMotion: 'reduce'
  },
  projects: modes.map(mode => ({ name: mode, use: { baseURL: address(mode) } })),
  webServer: modes.map(mode => ({
    command: '"' + python + '" tests/serve.py ' + mode + ' ' + ports[mode],
    url: address(mode),
    timeout: 30_000,
    reuseExistingServer: false
  }))
});
