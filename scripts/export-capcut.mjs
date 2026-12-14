import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { buildCampaignCapCutSpec, defaultCapCutDraftsDir, findKvaiPython } from './lib/capcut-spec.mjs';

const ROOT = process.cwd();

function runKvaiCapCut(args, root = ROOT) {
  const python = findKvaiPython(root);
  const cwd = path.join(root, 'dung-video');
  const raw = execFileSync(python, ['-m', 'kvai', ...args], {
    cwd,
    encoding: 'utf8',
    windowsHide: true
  });
  return JSON.parse(raw.trim());
}

export function getCapCutStatus({ draftsDir = null, root = ROOT } = {}) {
  const args = ['capcut-status', '--json'];
  if (draftsDir) args.push('--thu-muc-nhap', String(draftsDir));
  try {
    return runKvaiCapCut(args, root);
  } catch (err) {
    const dir = draftsDir || defaultCapCutDraftsDir();
    return {
      installed: fs.existsSync(dir),
      version: null,
      versions: [],
      drafts_dir: String(dir),
      drafts_exists: fs.existsSync(dir),
      root_meta_exists: fs.existsSync(path.join(String(dir), 'root_meta_info.json')),
      draft_count: 0,
      pro_only_policy: 'Chỉ dùng tính năng Free/Pro cục bộ (0 AI Credits / không gọi tính năng trả phí thêm).',
      warning: err.message
    };
  }
}

export function exportCampaignToCapCut({
  campaignPath,
  name = '',
  draftsDir = null,
  register = true,
  root = ROOT
}) {
  const absCampaign = path.isAbsolute(campaignPath) ? campaignPath : path.resolve(root, campaignPath);
  const outDir = path.join(path.dirname(absCampaign), 'out');
  fs.mkdirSync(outDir, { recursive: true });
  const spec = buildCampaignCapCutSpec({ campaignPath: absCampaign, root, name });
  const specPath = path.join(outDir, 'capcut-spec.json');
  fs.writeFileSync(specPath, JSON.stringify(spec, null, 2) + '\n', 'utf8');

  const args = ['capcut-tu-spec', specPath, '--json'];
  if (draftsDir) args.push('--thu-muc-nhap', String(draftsDir));
  if (!register) args.push('--khong-dang-ky');
  const result = runKvaiCapCut(args, root);
  return { ...result, spec_path: specPath };
}

export function exportKvaiSlugToCapCut({
  slug,
  name = '',
  draftsDir = null,
  workRoot = null,
  register = true,
  root = ROOT
}) {
  const args = ['capcut', slug, '--json'];
  if (name) args.push('--ten', name);
  if (draftsDir) args.push('--thu-muc-nhap', String(draftsDir));
  if (workRoot) args.push('--work-root', String(workRoot));
  if (!register) args.push('--khong-dang-ky');
  return runKvaiCapCut(args, root);
}

const isMain = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  const argv = process.argv.slice(2);
  const pos = argv.filter((a) => !a.startsWith('--'));
  const getFlag = (flag) => {
    const idx = argv.indexOf(flag);
    return idx >= 0 && idx + 1 < argv.length ? argv[idx + 1] : null;
  };
  const asJson = argv.includes('--json');
  const noRegister = argv.includes('--no-register');
  const draftsDir = getFlag('--drafts-dir');
  const name = getFlag('--name') || '';

  if (argv.includes('--status')) {
    const st = getCapCutStatus({ draftsDir });
    console.log(asJson ? JSON.stringify(st, null, 2) : `CapCut: ${st.installed ? 'Sẵn sàng' : 'Chưa thấy'} (${st.version || '?'}) — ${st.drafts_dir}`);
    process.exit(0);
  }

  const target = pos[0];
  if (!target) {
    console.error('Cách dùng: node scripts/export-capcut.mjs <campaigns/<id>/campaign.json> [--name "..."] [--drafts-dir "..."] [--no-register] [--json]');
    process.exit(1);
  }
  const res = exportCampaignToCapCut({ campaignPath: target, name, draftsDir, register: !noRegister });
  if (asJson) {
    console.log(JSON.stringify(res, null, 2));
  } else {
    console.log(`Đã xuất bản nháp CapCut Pro: ${res.draft_dir}`);
    console.log(`Kiểm duyệt: ${res.policy?.summary || 'Đạt chuẩn 0 AI Credits'}`);
    console.log('Mẹo: Nếu CapCut đang mở sẵn trong một dự án, hãy quay ra màn hình Trang chủ (Home) để thấy dự án mới.');
  }
}
