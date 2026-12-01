import fs from 'node:fs';
import path from 'node:path';

export const ROOT = process.cwd();
export const VERTICAL_FILTER =
  'scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30';

export function isFootageTrusted(campaign, clip) {
  if (campaign?.replaceSampleWithOwnAssets === false) return true;
  return Boolean(clip?.productId && clip.productId === campaign?.productId);
}

export function resolveTrustedSceneClip(scene, campaign, catalog, root = ROOT) {
  if (scene?.type !== 'real-footage' || typeof scene.footageId !== 'string' || !scene.footageId) return null;
  const clip = catalog?.get(scene.footageId);
  if (!clip || typeof clip.filePath !== 'string' || !clip.filePath || !isFootageTrusted(campaign, clip)) return null;
  try {
    const absPath = path.join(root, clip.filePath);
    return fs.existsSync(absPath) ? { clip, absPath } : null;
  } catch {
    return null;
  }
}

export function buildTrustedFootageArgs({ clipAbs, startSec, durSec, audioAbs, clipHasAudio, vf, encArgs, segOut }) {
  const args = ['-y', '-v', 'error', '-stream_loop', '-1', '-ss', Number(startSec).toFixed(2), '-t', String(durSec), '-i', clipAbs];
  if (audioAbs) {
    args.push('-i', audioAbs, '-vf', vf, '-map', '0:v:0', '-map', '1:a:0');
  } else {
    args.push('-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-vf', vf, '-map', '0:v:0', '-map', clipHasAudio ? '0:a:0' : '1:a:0');
  }
  args.push(...encArgs, '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-shortest', segOut);
  return args;
}

export function loadCatalog() {
  const p = path.join(ROOT, 'assets', 'footage', 'catalog.json');
  if (!fs.existsSync(p)) return new Map();
  const data = JSON.parse(fs.readFileSync(p, 'utf8'));
  return new Map((data.clips || []).map((c) => [c.id, c]));
}

// Trả về các cảnh quay thật kèm clip gốc đã tra từ catalog.
export function resolveFootageScenes(campaign, catalog) {
  const errors = [];
  const items = [];
  for (const scene of campaign.scenes) {
    if (scene.type !== 'real-footage') continue;
    const clip = catalog.get(scene.footageId);
    if (!clip) {
      errors.push(`Cảnh "${scene.id}": footageId "${scene.footageId || ''}" không có trong assets/footage/catalog.json`);
      continue;
    }
    const start = Number(scene.trimStartSec ?? 0);
    const end = Number(scene.trimEndSec ?? scene.durationSec);
    if (!(end > start)) {
      errors.push(`Cảnh "${scene.id}": trimEndSec phải lớn hơn trimStartSec`);
      continue;
    }
    if (end > clip.durationSec + 0.05) {
      errors.push(`Cảnh "${scene.id}": trimEndSec (${end}s) vượt thời lượng clip (${clip.durationSec}s)`);
      continue;
    }
    items.push({ scene, clip, start, end, dur: end - start, absPath: path.join(ROOT, clip.filePath) });
  }
  return { items, errors };
}
