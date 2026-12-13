import { expect, test, type APIRequestContext } from '@playwright/test';
import { createHash } from 'node:crypto';

function analysisPath(mode: string, source: string) {
  return mode === 'local'
    ? '/api/scenarios/industrial/analysis?bundle=' + source
    : '/data/industrial/' + source + '.json';
}

async function json(request: APIRequestContext, path: string) {
  const response = await request.get(path);
  expect(response.ok(), path).toBeTruthy();
  return response.json();
}

test('recorded observations, fixture and absent evidence yield distinct decisions', async ({ request }, info) => {
  const mode = info.project.name;
  const host = await json(request, analysisPath(mode, 'host-industrial'));
  expect(host.metadata.environment.native_qnx).toBe(false);
  expect(host.metadata.classification).toBe('actual_host');
  expect(host.events.length).toBe(44);
  expect(host.report.verdict).toBe('PASS');
  expect(host.report.counterexamples.length).toBeGreaterThan(0);
  expect(host.report.normal_sequence).toContain('take-snapshot');
  const fixture = await json(request, analysisPath(mode, 'fixture'));
  expect(fixture.report.classification).toBe('synthetic_fixture');
  const absent = await json(request, analysisPath(mode, 'none'));
  expect(absent.report.verdict).toBe('INCONCLUSIVE');
  expect(absent.events).toEqual([]);
  expect(absent.report.coverage.evidenced_edges).toBe(0);
});

test('the serving mode exposes its own inspection workflow', async ({ request }, info) => {
  if (info.project.name === 'local') {
    const scenario = await json(request, '/api/scenarios/relay');
    const valid = await request.post('/api/validate', { data: scenario });
    expect(valid.ok()).toBeTruthy();
    expect((await valid.json()).valid).toBe(true);
    const invalid = await request.post('/api/validate', { data: { ...scenario, unsupported: 1 } });
    expect(invalid.status()).toBe(422);
    expect((await invalid.json()).detail).toContain('unsupported');
    return;
  }
  const packagePath = '/data/industrial/bundles/host-industrial/';
  const manifest = await json(request, packagePath + 'manifest.json');
  expect(Object.keys(manifest.files)).toContain('events.jsonl');
  for (const [name, expected] of Object.entries(manifest.files)) {
    const response = await request.get(packagePath + encodeURIComponent(name));
    expect(response.ok(), name).toBeTruthy();
    expect(createHash('sha256').update(await response.body()).digest('hex')).toBe(expected);
  }
  const execution = await request.post('/api/experiments', { data: { scenario: 'industrial' } });
  expect([404, 405, 501]).toContain(execution.status());
});

test('recorded native release is reproducible and inspectable', async ({request}, info) => {
  const result = await json(request, analysisPath(info.project.name, 'qnx-industrial'));
  expect(result.report.classification).toBe('actual_native_qnx');
  expect(result.metadata.environment.target).toBe('QNX 8.0.0 x86_64');
  expect(result.report.normal_sequence).toContain('take-snapshot');
  expect(result.report.coverage.evidenced_edges).toBe(11);
  expect(result.events[20]).toMatchObject({check:'rollback.exposed',schema:2,verdict:'FAIL'});
  expect(result.events[36]).toMatchObject({check:'restored.health',schema:1,verdict:'PASS'});
  expect(result.events[20].versions).toEqual(result.events[36].versions);
});
