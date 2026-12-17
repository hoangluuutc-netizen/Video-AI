import { fileURLToPath, pathToFileURL } from 'node:url';
import fs from 'node:fs';
import http from 'node:http';
import crypto from 'node:crypto';
import path from 'node:path';
import setupSandbox from './global-setup.mjs';

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const dataRoot = path.join(repoRoot, '.e2e-tmp', 'data');
const controlPath = path.join(repoRoot, '.e2e-tmp', 'control.json');
let cleanupSandbox = null;
let stopping = false;
let controlServer = null;

async function stop() {
  if (stopping) return;
  stopping = true;
  process.chdir(repoRoot);
  controlServer?.close();
  if (cleanupSandbox) {
    const cleanup = cleanupSandbox;
    cleanupSandbox = null;
    await cleanup();
  }
  fs.rmSync(controlPath, { force: true });
  process.exit(0);
}

process.once('SIGINT', () => void stop());
process.once('SIGTERM', () => void stop());

function readRequestBody(request) {
  return new Promise((resolve, reject) => {
    let body = '';
    request.setEncoding('utf8');
    request.on('data', (chunk) => {
      body += chunk;
      if (body.length > 2048) reject(new Error('Request quá dài.'));
    });
    request.on('end', () => resolve(body));
    request.on('error', reject);
  });
}

try {
  // Bản sao và cấu hình $0 phải sẵn sàng trước khi mã server được nạp.
  cleanupSandbox = await setupSandbox();
  process.chdir(dataRoot);
  process.env.PORT = '4179';
  process.env.DASHBOARD_HOST = '127.0.0.1';
  process.env.DASHBOARD_KHONG_MO_APP = '1';
  process.env.DASHBOARD_KHONG_CHAY_KVAI = '1';
  const token = crypto.randomBytes(24).toString('hex');
  controlServer = http.createServer(async (request, response) => {
    if (request.method !== 'POST' || request.url !== '/shutdown') {
      response.writeHead(404).end();
      return;
    }
    try {
      const payload = JSON.parse(await readRequestBody(request));
      if (payload.token !== token) {
        response.writeHead(403).end();
        return;
      }
      response.writeHead(202).end('E2E server stopping');
      setTimeout(() => void stop(), 50);
    } catch {
      response.writeHead(400).end();
    }
  });
  await new Promise((resolve, reject) => {
    controlServer.once('error', reject);
    controlServer.listen(0, '127.0.0.1', resolve);
  });
  const address = controlServer.address();
  fs.writeFileSync(controlPath, JSON.stringify({ port: address.port, token }) + '\n', 'utf8');
  await import(pathToFileURL(path.join(dataRoot, 'scripts', 'dashboard-server.mjs')).href);
} catch (error) {
  console.error(error);
  process.chdir(repoRoot);
  controlServer?.close();
  if (cleanupSandbox) await cleanupSandbox();
  fs.rmSync(controlPath, { force: true });
  process.exitCode = 1;
}
