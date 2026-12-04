import { build } from 'vite';
import { zipSync } from 'fflate';
import { createHash } from 'node:crypto';
import { readFile, writeFile, readdir, mkdir } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import process from 'node:process';
import { Buffer } from 'node:buffer';
import { URL } from 'node:url';
import console from 'node:console';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const dev = process.argv.includes('--dev');
const origin = 'https://clubops-aub-chris.swedencentral.cloudapp.azure.com';
const origins = [
  origin,
  ...(dev
    ? [
        'http://127.0.0.1:5173',
        'http://127.0.0.1:5174',
        'http://localhost:5173',
        'http://127.0.0.1:8080',
      ]
    : []),
];
const outDir = join(root, dev ? 'dist-extension-test' : 'dist-extension');
const { key } = JSON.parse(await readFile(join(root, 'extension/preview-key.json'), 'utf8'));
const id = [...createHash('sha256').update(Buffer.from(key, 'base64')).digest().subarray(0, 16)]
  .map((byte) => String.fromCharCode(97 + (byte >> 4), 97 + (byte & 15)))
  .join('');
if (id !== 'njelgjkhcjlnmnkgfdgoncjmopmboohd')
  throw new Error('Preview extension key/id mismatch.');
await build({
  configFile: false,
  root: join(root, 'extension'),
  base: './',
  define: { __OSA_ORIGINS__: JSON.stringify(origins) },
  build: {
    modulePreload: false,
    outDir,
    emptyOutDir: true,
    sourcemap: false,
    minify: false,
    rollupOptions: {
      input: {
        popup: join(root, 'extension/popup.html'),
        background: join(root, 'extension/background.ts'),
        'app-bridge': join(root, 'extension/app-bridge.ts'),
      },
      output: { entryFileNames: '[name].js', chunkFileNames: 'chunks/[name]-[hash].js' },
    },
  },
});
const matches = [
  ...new Set(origins.map((url) => `${new URL(url).protocol}//${new URL(url).hostname}/*`)),
];
const manifest = {
  manifest_version: 3,
  name: 'ClubOps OSA form filler',
  description: 'Fill the OSA proposal from a saved ClubOps event. Review and submit yourself.',
  version: '1.0.0',
  minimum_chrome_version: '120',
  key,
  permissions: ['scripting', 'storage'],
  host_permissions: [...matches, 'https://forms.cloud.microsoft/*'],
  background: { service_worker: 'background.js', type: 'module' },
  action: { default_popup: 'popup.html', default_title: 'Fill OSA form with ClubOps' },
  content_scripts: [{ matches, js: ['app-bridge.js'], run_at: 'document_idle', all_frames: false }],
  externally_connectable: { matches },
  content_security_policy: {
    extension_pages: "script-src 'self'; object-src 'none'; connect-src 'none'",
  },
};
await writeFile(join(outDir, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`);
const archive = {};
async function collect(directory, prefix = '') {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    const name = `${prefix}${entry.name}`;
    if (entry.isDirectory()) await collect(path, `${name}/`);
    else
      archive[name] = [
        new Uint8Array(await readFile(path)),
        { mtime: new Date('2026-01-01T00:00:00Z') },
      ];
  }
}
await collect(outDir);
const zip = zipSync(archive);
if (!dev) {
  await mkdir(join(root, 'public'), { recursive: true });
  await writeFile(join(root, 'public/osa-extension-preview.zip'), zip);
}
console.log(
  `Extension ${id}: ${outDir}${dev ? ' (local test permissions)' : ' (production site only)'}`,
);
