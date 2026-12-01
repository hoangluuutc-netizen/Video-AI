import type { SceneItem } from './types';

export const UNAPPROVED_BACKGROUND_FILTER = 'blur(40px) brightness(0.55)';
export const UNAPPROVED_BACKGROUND_SCALE = 1.15;

export function backgroundTreatment(
  scene: Pick<SceneItem, 'type' | 'qcStatus' | 'footageTrusted'>,
): 'sharp' | 'blurred' {
  if (scene.type === 'real-footage') return scene.footageTrusted === true ? 'sharp' : 'blurred';
  return scene.qcStatus === 'approved' ? 'sharp' : 'blurred';
}
