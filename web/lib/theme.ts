// Table-units <-> pixels mapping and palette for the GamePigeon-style view.
//
// The table is rendered in PORTRAIT: the engine's long axis (table x, 0..L) runs
// VERTICALLY on screen with the foot/rack at the top; the short axis (table y,
// 0..W) runs horizontally. The Python engine stays the source of truth for all
// geometry (table size, ball radius, pockets) via /api/config — this file only
// maps table units -> pixels and holds the palette.

import type { Config, Vec } from "./api";

export const SCALE = 6.5; // px per table unit
export const RAIL = 26; // wood rail thickness around the felt, px

// Table length/width come from config at layout(); cache for the transform.
let _L = 100;

export function layout(cfg: Config) {
  _L = cfg.table.length;
  const playW = cfg.table.width * SCALE; // horizontal extent of felt (short axis)
  const playH = cfg.table.length * SCALE; // vertical extent of felt (long axis)
  return {
    playW,
    playH,
    width: playW + 2 * RAIL,
    height: playH + 2 * RAIL,
    ballPx: cfg.ball_radius * SCALE,
  };
}

// table (tx in [0,L] long axis, ty in [0,W] short axis) -> screen px.
// Foot (large tx) sits at the TOP of the screen, like the GamePigeon rack.
export function toPx(p: Vec | { x: number; y: number }): Vec {
  const tx = Array.isArray(p) ? p[0] : p.x;
  const ty = Array.isArray(p) ? p[1] : p.y;
  return [RAIL + ty * SCALE, RAIL + (_L - tx) * SCALE];
}

export function toTable(px: Vec): Vec {
  return [_L - (px[1] - RAIL) / SCALE, (px[0] - RAIL) / SCALE];
}

// GamePigeon-flavored palette.
export const COLORS = {
  feltLight: "#3a9b6e",
  felt: "#2f8a5f",
  feltDark: "#236f4c",
  feltLine: "#268a5b",
  wood: "#5c2f1e",
  woodLight: "#7a4129",
  woodDark: "#43210f",
  jaw: "#e9e2cd", // cream pocket cushions
  jawShade: "#cdc4a8",
  pocket: "#0a0a0a",
  diamond: "#efe8d2",
  cue: "#f6f3ec",
  line: "#fdfdfd",
  target: "#ffd65a",
  cueStick: "#caa56b",
  cueStickDark: "#8a6a3c",
  cueTip: "#d8d8d8",
  powerFill: "#79c7ff",
  spinDot: "#d5352f",
};

// Ball hues (GamePigeon-like). 1-7 solids; 9-15 stripes reuse 1-7 hues.
const HUES: Record<number, string> = {
  1: "#f2c200", // yellow
  2: "#1f49c9", // blue
  3: "#e0241b", // red
  4: "#6c2da0", // purple
  5: "#ef7d18", // orange
  6: "#138a44", // green
  7: "#7c1f1f", // maroon
};

export function ballFace(num: number): string {
  if (num === 0) return COLORS.cue;
  if (num === 8) return "#161616";
  return HUES[num] ?? HUES[num - 8];
}
