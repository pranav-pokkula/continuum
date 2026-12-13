import { expect, test, type Page } from '@playwright/test';

import { capture } from './capture';

const modules = [
  'Mission control', 'Architecture', 'Compatibility', 'Evolution',
  'Recovery lab', 'Experiments', 'Evidence', 'Scenario studio', 'Release report'
];

async function navigate(page: Page, name: string) {
  const navigation = page.getByRole('complementary');
  const button = navigation.getByRole('button', { name, exact: true });
  await button.focus();
  await button.press('Enter');
}

async function openHost(page: Page) {
  await page.goto('/?view=mission');
  const source = page.locator('select').filter({ has: page.locator('option[value="host-industrial"]') });
  await source.selectOption('host-industrial');
}

test('all nine workstation modules are available to keyboard navigation', async ({ page }, info) => {
  const failures: string[] = [];
  page.on('pageerror', error => failures.push(error.message));
  await openHost(page);
  const views: Record<string, string> = {
    'Mission control': 'mission', Evolution: 'evolution', 'Recovery lab': 'recovery', Evidence: 'evidence'
  };
  for (const name of modules) {
    await navigate(page, name);
    await expect(page.getByRole('main')).toBeVisible();
    await expect(page.getByRole('main').getByRole('heading', { name, exact: true, level: 1 })).toBeVisible();
    await expect(page.getByRole('main').getByRole('heading', {level: 2}).first()).toBeVisible();
    if (info.project.name === 'static' && views[name]) {
      await capture(page, views[name]);
    }
  }
  expect(failures).toEqual([]);
});

test('source selection preserves release uncertainty and provenance', async ({ page }) => {
  await openHost(page);
  const source = page.locator('select').filter({ has: page.locator('option[value="host-industrial"]') });
  await source.selectOption('host-industrial');
  await expect(page.getByRole('main')).toContainText(/pass/i);
  await source.selectOption('none');
  await expect(page.getByRole('main')).toContainText(/inconclusive/i);
  await source.selectOption('fixture');
  await expect(page.getByRole('main')).toContainText(/pass/i);
  const workload = page.locator('select').filter({ has: page.locator('option[value="relay"]') });
  await workload.selectOption('relay');
  await expect(source).toHaveCount(0);
  await navigate(page, 'Release report');
  await expect(page.getByRole('main')).toContainText(/relay/i);
});

test('filters incompatible versions, inspects raw evidence and distinguishes migration history', async ({ page }) => {
  await openHost(page);
  await navigate(page, 'Compatibility');
  await page.getByRole('combobox', { name: /^Outcome/ }).selectOption('FAIL');
  await page.getByLabel('Service version').selectOption('sensor=2');
  await expect(page.getByRole('main').locator('tbody tr')).toHaveCount(2);
  await page.getByRole('button', { name: 'wire_unsupported' }).first().click();
  await expect(page.getByRole('main').locator('pre')).toContainText('matrix.211');
  await navigate(page, 'Evolution');
  const state = page.getByLabel('Inspect state');
  await state.selectOption('protected');
  const protectedHash = await page.locator('.graph-detail code').textContent();
  await state.selectOption('exposed');
  const exposedHash = await page.locator('.graph-detail code').textContent();
  expect(protectedHash).toMatch(/^[a-f0-9]{64}$/);
  expect(exposedHash).toMatch(/^[a-f0-9]{64}$/);
  expect(protectedHash).not.toBe(exposedHash);
  await expect(page.getByRole('main').locator('tbody')).toContainText('rollback');
});

test('rechecks recorded artifacts and surfaces tampered static evidence', async ({ page }, info) => {
  await openHost(page);
  await navigate(page, 'Evidence');
  const verify = page.getByRole('button', { name: 'Verify integrity' });
  await verify.click();
  await expect(page.getByRole('main')).toContainText('Verified all manifest entries.');
  await page.getByLabel('Filter observations').selectOption('FAIL');
  const evidence = page.getByRole('main');
  await expect(evidence.locator('tbody tr')).toHaveCount(8);
  await evidence.getByRole('button', {name: 'rollback.exposed'}).click();
  await expect(evidence.getByRole('heading', {name:'Selected observation'})).toBeVisible();
  await expect(evidence.locator('.subpanel pre')).toContainText('rollback.exposed');
  if (info.project.name === 'static') {
    await page.route('**/bundles/host-industrial/events.jsonl', route => route.fulfill({ body: '{}\n' }));
    await verify.click();
    await expect(evidence).toContainText('SHA-256 mismatch for events.jsonl');
  }
});

test('edits and exports a scenario and exposes validation only where supported', async ({ page }, info) => {
  await openHost(page);
  await navigate(page, 'Scenario studio');
  const editor = page.getByRole('textbox', { name: 'Scenario JSON' });
  const scenario = JSON.parse(await editor.inputValue());
  scenario.extra_field = true;
  const edited = JSON.stringify(scenario, null, 2);
  await editor.fill(edited);
  const validate = page.getByRole('button', { name: 'Validate' });
  if (info.project.name === 'local') {
    await validate.click();
    await expect(page.getByRole('main')).toContainText('extra_field');
    delete scenario.extra_field;
    await editor.fill(JSON.stringify(scenario));
    await validate.click();
    await expect(page.getByRole('main').getByRole('status')).toContainText(/Valid scenario.+SHA-256/);
  } else {
    await expect(validate).toBeDisabled();
  }
  const saved = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export', exact: true }).click();
  const file = await saved;
  expect(file.suggestedFilename()).toEqual('scenario.json');
  const stream = await file.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream!) chunks.push(chunk as Buffer);
  expect(JSON.parse(Buffer.concat(chunks).toString())).toEqual(scenario);
});

test('recovery lab separates an interrupted migration from restoration', async ({ page }, info) => {
  await openHost(page);
  await navigate(page, 'Recovery lab');
  const branch = page.getByRole('combobox', { name: /^Branch/ });
  await branch.selectOption('exposed_interruption');
  await expect(page.getByRole('main').locator('tbody')).toContainText('rollback.exposed');
  if (info.project.name === 'static') {
    await page.getByRole('button', {name: 'rollback.exposed'}).click();
    await expect(page.locator('.subpanel')).toContainText(/state_unsupported|schema_unsupported|state_invalid|"verdict": "FAIL"/);
    await capture(page, 'rollback');
  }
  await branch.selectOption('protected_interruption');
  await expect(page.getByRole('main').locator('tbody')).toContainText('restore.protected');
  await expect(page.getByRole('main').locator('tbody')).not.toContainText('rollback.exposed');
  if (info.project.name === 'static') {
    await expect(page.getByRole('button', {name:'Run full suite'})).toBeDisabled();
  }
});

test('compares observed counter histories and checks the damaged witness', async ({page}, info) => {
  await page.goto('/');
  await navigate(page, 'Recovery blind spot');
  await expect(page.getByText('Both histories returned the same error.')).toBeVisible();
  await expect(page.locator('#counter-trials tbody tr')).toHaveCount(4);
  for (const action of ['Inspect the counter','Replay with receipt']) {
    await page.getByRole('button',{name:action,exact:true}).click();
    await expect(page.locator('#counter-trials tbody tr')).toHaveCount(2);
    const offline = info.project.name === 'static';
    await page.getByRole('button',{name:offline?'Show recorded check':'Verify policy'}).click();
    await expect(page.locator('#proof [role=status]')).toContainText('ACCEPTED');
    await page.getByRole('button',{name:offline?'Show recorded rejection':'Check damaged certificate'}).click();
    await expect(page.locator('#proof [role=status]')).toContainText('REJECTED');
  }
});
