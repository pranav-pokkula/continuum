import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';
import type { Page } from '@playwright/test';

/** Optional demonstration captures come from the built app serving reviewed observations. */
export async function capture(page: Page, view: string) {
  if (process.env.CONTINUUM_DEMO_FRAMES !== '1') return;
  const directory = resolve('../build/demo');
  await mkdir(directory, { recursive: true });
  await page.screenshot({
    path: resolve(directory, 'ui-' + view + '.png'), animations: 'disabled',
    clip: { x: 0, y: 0, width: 1600, height: 900 }
  });
}
