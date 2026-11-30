import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { fileURLToPath } from 'node:url';

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const sandboxRoot = path.join(repoRoot, '.e2e-tmp', 'data');
const markerPath = path.join(sandboxRoot, '.__codex-e2e-sandbox.json');

export default async function globalTeardown() {
  const controlPath = path.join(repoRoot, '.e2e-tmp', 'control.json');
  if (fs.existsSync(controlPath)) {
    const { port, token } = JSON.parse(fs.readFileSync(controlPath, 'utf8'));
    await new Promise((resolve, reject) => {
      const request = http.request({
        hostname: '127.0.0.1',
        port,
        path: '/shutdown',
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      }, (response) => {
        response.resume();
        response.on('end', resolve);
      });
      request.on('error', reject);
      request.end(JSON.stringify({ token }));
    });

    const deadline = Date.now() + 5000;
    while (fs.existsSync(markerPath) && Date.now() < deadline) {
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
  }

  if (fs.existsSync(markerPath)) fs.rmSync(sandboxRoot, { recursive: true, force: true });
  fs.rmSync(controlPath, { force: true });
}
