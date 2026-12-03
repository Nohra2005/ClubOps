import type { Reporter, TestCase, TestResult, FullResult } from '@playwright/test/reporter';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

export default class CampaignReporter implements Reporter {
  private started = new Date().toISOString();
  private sourceSha = execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  private sourceDirty = spawnSync('git', ['diff', '--quiet']).status !== 0;
  private sourceFiles = Object.fromEntries(
    [
      'api/client.ts',
      'api/contract-responses.ts',
      'pages/NewEvent.tsx',
      'pages/EventDetail.tsx',
      'components/AgentSteps.tsx',
      'AppContext.tsx',
    ].map((path) => [
      path,
      createHash('sha256')
        .update(readFileSync(new URL('../../src/' + path, import.meta.url)))
        .digest('hex'),
    ]),
  );
  private rows: unknown[] = [];
  onTestEnd(test: TestCase, result: TestResult) {
    const receipt = result.attachments.find((a) => a.name === 'c54-receipt');
    this.rows.push({
      case_id: test.title.match(/[IPRV]\d{2}/)?.[0],
      title: test.title,
      project: test.parent.project()?.name,
      repeat: test.repeatEachIndex + 1,
      retry: result.retry,
      status: result.status,
      expected_status: test.expectedStatus,
      duration_ms: result.duration,
      errors: result.errors.map((e) =>
        (e.message || '')
          .replace(new RegExp(String.fromCharCode(27) + '\\[[0-9;]*m', 'g'), '')
          .replace(/[A-Z]:\\[^\n]+/g, '<local-path>')
          .slice(0, 1800),
      ),
      receipt: receipt?.body ? JSON.parse(receipt.body.toString()) : null,
    });
  }
  onEnd(result: FullResult) {
    const path = resolve(process.env.C54_REPORT || '../output/c54-campaign.json');
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(
      path,
      JSON.stringify(
        {
          version: 1,
          started_at_utc: this.started,
          finished_at_utc: new Date().toISOString(),
          source_sha: this.sourceSha,
          source_dirty: this.sourceDirty,
          source_file_sha256: this.sourceFiles,
          protocol_sha256: createHash('sha256')
            .update(readFileSync(new URL('./protocol.json', import.meta.url)))
            .digest('hex'),
          status: result.status,
          rows: this.rows,
        },
        null,
        2,
      ) + '\n',
    );
  }
}
