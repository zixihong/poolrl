// Table-units <-> pixels mapping and palette. Mirrors pool/ui/theme.py so the
// web view matches the (former) pygame look. The Python engine stays the source
// of truth for geometry values (table size, ball radius) via /api/config.

import type { Config, Vec } from "./api";

export const SCALE = 9; // px per table unit
export const RAIL = 46;
export const HUD_H = 70;

export function layout(cfg: Config) {
  const playW = cfg.table.length * SCALE;
  const playH = cfg.table.width * SCALE;
  return {
    playW,
    playH,
    width: playW + 2 * RAIL,
    height: playH + 2 * RAIL + HUD_H,
    ballPx: cfg.ball_radius * SCALE,
  };
}

export function toPx(p: Vec | { x: number; y: number }): Vec {
  const x = Array.isArray(p) ? p[0] : p.x;
  const y = Array.isArray(p) ? p[1] : p.y;
  return [RAIL + x * SCALE, RAIL + y * SCALE];
}

export function toTable(px: Vec): Vec {
  return [(px[0] - RAIL) / SCALE, (px[1] - RAIL) / SCALE];
}

export const COLORS = {
  bg: "#16161a",
  felt: "#22743c",
  feltDark: "#1c6433",
  rail: "#58361c",
  railLight: "#6e4626",
  pocket: "#0c0c0c",
  pocketRim: "#3c3c3c",
  diamond: "#e0d6bc",
  cue: "#f4f0e6",
  line: "#ffffff",
  target: "#ffd65a",
  text: "#ececec",
  textDim: "#aaaaaa",
  powerBg: "#282828",
  powerFg: "#ebc43c",
  foul: "#f0b450",
};

const HUES: Record<number, string> = {
  1: "#f0c800",
  2: "#1c46af",
  3: "#cd2323",
  4: "#6e2896",
  5: "#f07814",
  6: "#147a3c",
  7: "#822323",
};

export function ballFace(num: number): string {
  if (num === 0) return COLORS.cue;
  if (num === 8) return "#141414";
  return HUES[num] ?? HUES[num - 8];
}
