// Đo chỉ số tĩnh của hệ thống cho chu trình tối ưu (CHỈ ĐỌC, không ghi gì).
// Mỗi vòng chạy lại cùng cách đo để so trước/sau một cách khách quan.
// Cách dùng: node scripts/do-chi-so.mjs            → bảng Markdown
//            node scripts/do-chi-so.mjs --json     → JSON
import fs from 'node:fs';
import path from 'node:path';
import { estimateVideoCost } from './lib/cost-ledger.mjs';

const ROOT = process.cwd();
const read = (rel) => (fs.existsSync(path.join(ROOT, rel)) ? fs.readFileSync(path.join(ROOT, rel), 'utf8') : '');
const lines = (rel) => read(rel).split('\n').length;
const count = (text, re) => (text.match(re) || []).length;
const listFiles = (dir, ext) =>
  fs.existsSync(path.join(ROOT, dir)) ? fs.readdirSync(path.join(ROOT, dir)).filter((f) => f.endsWith(ext)).map((f) => path.posix.join(dir, f)) : [];

const html = read('dashboard/index.html');
const kolHtml = read('dashboard/kol-studio.html');
const server = read('scripts/dashboard-server.mjs');
const scriptFiles = [...listFiles('scripts', '.mjs'), ...listFiles('scripts/lib', '.mjs')];
const unitFiles = listFiles('scripts/tests', '.test.mjs');
const e2eFiles = listFiles('tests/e2e', '.spec.ts');
const pkg = JSON.parse(read('package.json') || '{}');

// Chiến dịch mẫu: độ dài video theo kế hoạch cảnh
const camp = JSON.parse(read('campaigns/sample-campaign/campaign.json') || '{"scenes":[]}');
const planSec = (camp.scenes || []).reduce((s, x) => s + Number(x.durationSec || 0), 0);

// Chi phí ước tính mỗi video theo cấu hình hiện tại (chỉ đọc tên model, không đọc key)
let costUsd = null;
try {
  const cfg = JSON.parse(read('assets/brand-kit/ai-config.json') || '{}');
  const aiScenes = (camp.scenes || []).filter((s) => /^ai-/.test(s.type || '')).length;
  costUsd = estimateVideoCost({
    imageModel: cfg.imageModel,
    videoModel: cfg.videoModel,
    ttsModel: cfg.ttsModel,
    aiSceneCount: Math.min(aiScenes, Number(cfg.selectiveAiCount || 1)),
    maxUsd: cfg.maxCostUsdPerVideo
  }).totalUsd;
} catch {
  costUsd = null;
}

const metrics = {
  'Mã — dashboard/app.js (dòng)': lines('dashboard/app.js'),
  'Mã — dashboard/index.html (dòng)': lines('dashboard/index.html'),
  'Mã — dashboard/styles.css (dòng)': lines('dashboard/styles.css'),
  'Mã — scripts/dashboard-server.mjs (dòng)': lines('scripts/dashboard-server.mjs'),
  'Mã — scripts/ + scripts/lib (tệp)': scriptFiles.length,
  'Mã — scripts/ + scripts/lib (dòng)': scriptFiles.reduce((s, f) => s + lines(f), 0),
  'Giao diện — nút <button> (Dashboard)': count(html, /<button\b/g),
  'Giao diện — nút <button> (KOL Studio)': count(kolHtml, /<button\b/g),
  'Giao diện — onclick/onchange/oninput (Dashboard)': count(html, /\son(click|change|input)=/g),
  'Giao diện — data-testid (Dashboard)': count(html, /data-testid=/g),
  'API — số endpoint': count(server, /url\.pathname === '\/api\//g),
  'Phụ thuộc — dependencies + devDependencies': Object.keys(pkg.dependencies || {}).length + Object.keys(pkg.devDependencies || {}).length,
  'Test — tệp unit / số test()': `${unitFiles.length} / ${unitFiles.reduce((s, f) => s + count(read(f), /^\s*test\(/gm), 0)}`,
  'Test — tệp e2e / số kịch bản': `${e2eFiles.length} / ${e2eFiles.reduce((s, f) => s + count(read(f), /^\s*test\(/gm), 0)}`,
  'Video mẫu — số cảnh / tổng giây theo kế hoạch': `${(camp.scenes || []).length} / ${planSec}`,
  'Chi phí ước tính / video (cấu hình hiện tại, USD)': costUsd
};

if (process.argv.includes('--json')) {
  console.log(JSON.stringify(metrics, null, 2));
} else {
  console.log('| Chỉ số | Giá trị |\n|---|---|');
  for (const [k, v] of Object.entries(metrics)) console.log(`| ${k} | ${v} |`);
}
