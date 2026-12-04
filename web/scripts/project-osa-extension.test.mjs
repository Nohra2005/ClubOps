import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { unzipSync, strFromU8 } from 'fflate';
import process from 'node:process';

test('production extension archive has narrow origins, no runtime downloads, and a standalone relay', async () => {
  execFileSync(process.execPath, ['scripts/build-osa-extension.mjs'], { stdio: 'pipe' });
  const archive = unzipSync(new Uint8Array(await readFile('public/osa-extension-preview.zip')));
  const manifest = JSON.parse(strFromU8(archive['manifest.json']));
  assert.equal(manifest.manifest_version, 3);
  assert.deepEqual(manifest.permissions, ['scripting', 'storage']);
  assert.deepEqual(manifest.host_permissions, [
    'https://clubops-aub-chris.swedencentral.cloudapp.azure.com/*',
    'https://forms.cloud.microsoft/*',
  ]);
  assert.deepEqual(manifest.externally_connectable.matches, [manifest.host_permissions[0]]);
  assert.deepEqual(manifest.content_scripts[0].matches, [manifest.host_permissions[0]]);
  assert.equal(manifest.content_scripts[0].all_frames, false);
  assert.match(manifest.content_security_policy.extension_pages, /connect-src 'none'/);
  assert.doesNotMatch(JSON.stringify(manifest), /localhost|127\.0\.0\.1|<all_urls>/);
  assert.ok(archive[manifest.background.service_worker]);
  assert.ok(archive[manifest.action.default_popup]);
  const relay = strFromU8(archive['app-bridge.js']);
  assert.doesNotMatch(relay, /^import\s|^export\s/m);
  assert.doesNotMatch(relay, /localhost|127\.0\.0\.1/);
  for (const name of Object.keys(archive)) {
    assert.doesNotMatch(name, /\.map$|\.env|node_modules|private|\.pem$/);
    if (name.endsWith('.js')) {
      const source = strFromU8(archive[name]);
      assert.doesNotMatch(source, /\beval\s*\(|new Function\s*\(|fetch\s*\(/);
      assert.doesNotMatch(source, /storage\.(local|sync)\.set/);
    }
  }
});
