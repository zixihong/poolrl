// Aim-assist guideline: ray-cast the cue path with cushion reflections + ghost
// ball, identical in spirit to pool/ui/aim.py. This is a *preview only* (no
// physics dynamics); the actual shot is computed authoritatively by the engine.
// It uses the table geometry from /api/config so the numbers match the engine.

import type { Ball, Config, Vec } from "./api";

const EPS = 1e-6;

const sub = (a: Vec, b: Vec): Vec => [a[0] - b[0], a[1] - b[1]];
const add = (a: Vec, b: Vec): Vec => [a[0] + b[0], a[1] + b[1]];
const scale = (a: Vec, s: number): Vec => [a[0] * s, a[1] * s];
const dot = (a: Vec, b: Vec): number => a[0] * b[0] + a[1] * b[1];
const cross = (a: Vec, b: Vec): number => a[0] * b[1] - a[1] * b[0];

function normalize(v: Vec): Vec {
  const n = Math.hypot(v[0], v[1]);
  return n < EPS ? [0, 0] : [v[0] / n, v[1] / n];
}

function nearestBall(pos: Vec, d: Vec, balls: Ball[], twoR: number) {
  let bestT: number | null = null;
  let bestBall: Ball | null = null;
  for (const b of balls) {
    if (b.is_cue || b.state !== "on_table") continue;
    const f = sub(pos, [b.x, b.y]);
    const bq = 2 * dot(f, d);
    const cq = dot(f, f) - twoR * twoR;
    const disc = bq * bq - 4 * cq;
    if (disc < 0) continue;
    const t = (-bq - Math.sqrt(disc)) / 2;
    if (t > EPS && (bestT === null || t < bestT)) {
      bestT = t;
      bestBall = b;
    }
  }
  return { t: bestT, ball: bestBall };
}

function nearestCushion(pos: Vec, d: Vec, cfg: Config) {
  let bestT: number | null = null;
  let bestN: Vec | null = null;
  const r = cfg.ball_radius;
  for (const cu of cfg.cushions) {
    const n = cu.n;
    if (dot(d, n) >= 0) continue; // not approaching this rail
    const a = add(cu.a, scale(n, r));
    const b = add(cu.b, scale(n, r));
    const s = sub(b, a);
    const rxs = cross(d, s);
    if (Math.abs(rxs) < EPS) continue;
    const ap = sub(a, pos);
    const t = cross(ap, s) / rxs;
    const u = cross(ap, d) / rxs;
    if (t > EPS && u >= -0.01 && u <= 1.01 && (bestT === null || t < bestT)) {
      bestT = t;
      bestN = n;
    }
  }
  return { t: bestT, n: bestN };
}

export interface AimTrace {
  points: Vec[];
  ghost: Vec | null;
  targetDir: Vec | null;
}

export function traceAim(
  cfg: Config,
  balls: Ball[],
  cuePos: Vec,
  angle: number,
  maxBounces = 3,
): AimTrace {
  let d: Vec = [Math.cos(angle), Math.sin(angle)];
  let pos: Vec = [cuePos[0], cuePos[1]];
  const points: Vec[] = [[pos[0], pos[1]]];
  const twoR = 2 * cfg.ball_radius;
  let ghost: Vec | null = null;
  let targetDir: Vec | null = null;

  for (let i = 0; i <= maxBounces; i++) {
    const { t: tb, ball } = nearestBall(pos, d, balls, twoR);
    const { t: tc, n } = nearestCushion(pos, d, cfg);
    if (tb !== null && (tc === null || tb <= tc) && ball) {
      ghost = add(pos, scale(d, tb));
      points.push(ghost);
      targetDir = normalize(sub([ball.x, ball.y], ghost));
      break;
    }
    if (tc !== null && n) {
      const hit = add(pos, scale(d, tc));
      points.push(hit);
      const vn = dot(d, n);
      d = sub(d, scale(n, 2 * vn)); // reflect
      pos = add(hit, scale(d, 1e-3));
    } else {
      points.push(add(pos, scale(d, cfg.table.length)));
      break;
    }
  }
  return { points, ghost, targetDir };
}
