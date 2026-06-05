"use client";

import { useEffect, useRef, useState } from "react";

import {
  Ball,
  Config,
  GameState,
  Shot,
  Vec,
  getConfig,
  newGame,
  resetGame,
  takeShot,
} from "@/lib/api";
import { traceAim } from "@/lib/geometry";
import {
  COLORS,
  HUD_H,
  RAIL,
  SCALE,
  ballFace,
  layout,
  toPx,
  toTable,
} from "@/lib/theme";

const PULL_PX = 240; // mouse drag distance for full power
const SPIN_STEP = 0.1;
const FRAME_STEP = 2; // animation playback speed (frames per tick)

type Mode = "loading" | "placing" | "aiming" | "animating" | "over";

interface Scene {
  cfg: Config | null;
  lay: ReturnType<typeof layout> | null;
  gameId: string;
  state: GameState | null;
  mode: Mode;
  aimAngle: number;
  power: number;
  charging: boolean;
  pressPx: Vec;
  spin: Vec;
  cueFromHand: boolean;
  frames: (Vec | null)[][];
  ballOrder: number[];
  frameIndex: number;
  pendingState: GameState | null;
  mouse: Vec;
  busy: boolean;
}

function cueBall(state: GameState): Ball | undefined {
  return state.balls.find((b) => b.is_cue);
}

export default function PoolTable() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const sceneRef = useRef<Scene>({
    cfg: null,
    lay: null,
    gameId: "",
    state: null,
    mode: "loading",
    aimAngle: 0,
    power: 0,
    charging: false,
    pressPx: [0, 0],
    spin: [0, 0],
    cueFromHand: false,
    frames: [],
    ballOrder: [],
    frameIndex: 0,
    pendingState: null,
    mouse: [0, 0],
    busy: false,
  });
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [err, setErr] = useState<string>("");

  // ---- helpers ---------------------------------------------------------- //
  function enterTurn(state: GameState) {
    const s = sceneRef.current;
    s.state = state;
    s.aimAngle = 0;
    s.power = 0;
    s.charging = false;
    s.spin = [0, 0];
    s.cueFromHand = false;
    s.frames = [];
    s.frameIndex = 0;
    if (state.result !== "ongoing") {
      s.mode = "over";
      return;
    }
    if (state.ball_in_hand) {
      const cue = cueBall(state);
      if (cue) {
        cue.state = "on_table"; // may have been pocketed on a scratch
        if (state.kitchen_only) {
          cue.x = (s.cfg?.head_string_x ?? 25) * 0.6;
          cue.y = (s.cfg?.table.width ?? 50) / 2;
        } else {
          cue.x = (s.cfg?.table.length ?? 100) / 2;
          cue.y = (s.cfg?.table.width ?? 50) / 2;
        }
      }
      s.mode = "placing";
    } else {
      s.mode = "aiming";
    }
  }

  function legalPlace(pos: Vec): boolean {
    const s = sceneRef.current;
    if (!s.cfg || !s.state) return false;
    const r = s.cfg.ball_radius;
    const { length: L, width: W } = s.cfg.table;
    if (pos[0] < r || pos[0] > L - r || pos[1] < r || pos[1] > W - r) return false;
    if (s.state.kitchen_only && pos[0] > s.cfg.head_string_x + 1e-9) return false;
    for (const b of s.state.balls) {
      if (b.is_cue || b.state !== "on_table") continue;
      if (Math.hypot(pos[0] - b.x, pos[1] - b.y) < 2 * r) return false;
    }
    return true;
  }

  async function shoot() {
    const s = sceneRef.current;
    if (!s.state || s.busy) return;
    const cue = cueBall(s.state);
    const input = {
      angle: s.aimAngle,
      power: s.power,
      spin: s.spin,
      cue_ball_pos: s.cueFromHand && cue ? ([cue.x, cue.y] as Vec) : null,
    };
    s.busy = true;
    try {
      const { shot, state } = await takeShot(s.gameId, input);
      startAnimation(shot, state);
    } catch (e) {
      setErr(String(e));
    } finally {
      s.busy = false;
    }
  }

  function startAnimation(shot: Shot, state: GameState) {
    const s = sceneRef.current;
    s.frames = shot.frames;
    s.ballOrder = shot.ball_order;
    s.frameIndex = 0;
    s.pendingState = state;
    s.mode = "animating";
  }

  async function doNewGame() {
    const s = sceneRef.current;
    try {
      if (s.gameId) {
        const { state } = await resetGame(s.gameId);
        enterTurn(state);
      } else {
        const { id, state } = await newGame();
        s.gameId = id;
        enterTurn(state);
      }
    } catch (e) {
      setErr(String(e));
    }
  }

  // ---- mount ------------------------------------------------------------ //
  useEffect(() => {
    let cancelled = false;
    let raf = 0;
    const canvas = canvasRef.current;
    if (!canvas) return;

    const onMove = (e: MouseEvent) => {
      const s = sceneRef.current;
      const rect = canvas.getBoundingClientRect();
      const px: Vec = [e.clientX - rect.left, e.clientY - rect.top];
      s.mouse = px;
      if (!s.state) return;
      if (s.mode === "placing") {
        const cand = toTable(px);
        if (legalPlace(cand)) {
          const cue = cueBall(s.state);
          if (cue) {
            cue.x = cand[0];
            cue.y = cand[1];
          }
        }
      } else if (s.mode === "aiming") {
        if (s.charging) {
          const d = Math.hypot(px[0] - s.pressPx[0], px[1] - s.pressPx[1]);
          s.power = Math.min(1, d / PULL_PX);
        } else {
          const cue = cueBall(s.state);
          if (cue) {
            const t = toTable(px);
            const dx = t[0] - cue.x;
            const dy = t[1] - cue.y;
            if (Math.hypot(dx, dy) > 1e-6) s.aimAngle = Math.atan2(dy, dx);
          }
        }
      }
    };

    const onDown = (e: MouseEvent) => {
      if (e.button !== 0) return;
      const s = sceneRef.current;
      const rect = canvas.getBoundingClientRect();
      const px: Vec = [e.clientX - rect.left, e.clientY - rect.top];
      if (s.mode === "placing") {
        if (legalPlace(toTable(px))) {
          s.cueFromHand = true;
          s.mode = "aiming";
        }
      } else if (s.mode === "aiming") {
        s.charging = true;
        s.pressPx = px;
      }
    };

    const onUp = (e: MouseEvent) => {
      if (e.button !== 0) return;
      const s = sceneRef.current;
      if (s.mode === "aiming" && s.charging) {
        s.charging = false;
        if (s.power > 0.05) shoot();
        else s.power = 0;
      }
    };

    const onKey = (e: KeyboardEvent) => {
      const s = sceneRef.current;
      if (e.key === "r" && s.mode === "over") doNewGame();
      if (s.mode !== "aiming") return;
      if (e.key === "ArrowLeft") s.spin[0] = Math.max(-1, s.spin[0] - SPIN_STEP);
      else if (e.key === "ArrowRight") s.spin[0] = Math.min(1, s.spin[0] + SPIN_STEP);
      else if (e.key === "ArrowUp") s.spin[1] = Math.min(1, s.spin[1] + SPIN_STEP);
      else if (e.key === "ArrowDown") s.spin[1] = Math.max(-1, s.spin[1] - SPIN_STEP);
    };

    canvas.addEventListener("mousemove", onMove);
    canvas.addEventListener("mousedown", onDown);
    window.addEventListener("mouseup", onUp);
    window.addEventListener("keydown", onKey);
    canvas.addEventListener("contextmenu", (e) => e.preventDefault());

    (async () => {
      try {
        const cfg = await getConfig();
        if (cancelled) return;
        const lay = layout(cfg);
        const dpr = window.devicePixelRatio || 1;
        canvas.width = lay.width * dpr;
        canvas.height = lay.height * dpr;
        canvas.style.width = `${lay.width}px`;
        canvas.style.height = `${lay.height}px`;
        const ctx = canvas.getContext("2d")!;
        ctx.scale(dpr, dpr);

        const s = sceneRef.current;
        s.cfg = cfg;
        s.lay = lay;

        const { id, state } = await newGame();
        if (cancelled) return;
        s.gameId = id;
        enterTurn(state);
        setStatus("ready");

        const tick = () => {
          if (cancelled) return;
          stepAnimation();
          draw(ctx);
          raf = requestAnimationFrame(tick);
        };
        raf = requestAnimationFrame(tick);
      } catch (e) {
        if (!cancelled) {
          setErr(String(e));
          setStatus("error");
        }
      }
    })();

    return () => {
      cancelled = true;
      cancelAnimationFrame(raf);
      canvas.removeEventListener("mousemove", onMove);
      canvas.removeEventListener("mousedown", onDown);
      window.removeEventListener("mouseup", onUp);
      window.removeEventListener("keydown", onKey);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ---- animation stepping ---------------------------------------------- //
  function stepAnimation() {
    const s = sceneRef.current;
    if (s.mode !== "animating") return;
    s.frameIndex += FRAME_STEP;
    if (s.frameIndex >= s.frames.length) {
      const next = s.pendingState;
      s.pendingState = null;
      if (next) enterTurn(next);
    }
  }

  // ---- drawing ---------------------------------------------------------- //
  function draw(ctx: CanvasRenderingContext2D) {
    const s = sceneRef.current;
    if (!s.cfg || !s.lay) return;
    drawTable(ctx, s);
    if (s.mode === "animating") drawAnimationFrame(ctx, s);
    else if (s.state) drawBalls(ctx, s, s.state.balls);

    if (s.mode === "aiming" && s.state) drawAim(ctx, s);
    if (s.mode === "placing") drawPlacing(ctx, s);
    drawHud(ctx, s);
    if (s.mode === "over") drawOver(ctx, s);
  }

  return (
    <div>
      <div className="toolbar">
        <button onClick={doNewGame}>New game</button>
        <span className="sub">
          {status === "error"
            ? `backend error — is the API running on :8000? (${err})`
            : status === "loading"
              ? "connecting to engine…"
              : ""}
        </span>
      </div>
      <canvas ref={canvasRef} />
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Pure drawing helpers (operate on the canvas + scene; no React)
// --------------------------------------------------------------------------- //
function diamond(ctx: CanvasRenderingContext2D, cx: number, cy: number, size: number) {
  ctx.beginPath();
  ctx.moveTo(cx, cy - size);
  ctx.lineTo(cx + size, cy);
  ctx.lineTo(cx, cy + size);
  ctx.lineTo(cx - size, cy);
  ctx.closePath();
  ctx.fill();
}

function drawTable(ctx: CanvasRenderingContext2D, s: Scene) {
  const cfg = s.cfg!;
  const lay = s.lay!;
  ctx.fillStyle = COLORS.bg;
  ctx.fillRect(0, 0, lay.width, lay.height);

  ctx.fillStyle = COLORS.rail;
  roundRect(ctx, 0, 0, lay.width, lay.playH + 2 * RAIL, 18);
  ctx.fill();
  ctx.strokeStyle = COLORS.railLight;
  ctx.lineWidth = 3;
  roundRect(ctx, 1.5, 1.5, lay.width - 3, lay.playH + 2 * RAIL - 3, 16);
  ctx.stroke();

  ctx.fillStyle = COLORS.felt;
  ctx.fillRect(RAIL, RAIL, lay.playW, lay.playH);
  ctx.strokeStyle = COLORS.feltDark;
  ctx.lineWidth = 2;
  ctx.strokeRect(RAIL, RAIL, lay.playW, lay.playH);

  // diamonds
  ctx.fillStyle = COLORS.diamond;
  for (let i = 1; i < 8; i++) {
    if (i === 4) continue;
    const x = toPx([(cfg.table.length * i) / 8, 0])[0];
    diamond(ctx, x, RAIL / 2, 4);
    diamond(ctx, x, RAIL + lay.playH + RAIL / 2, 4);
  }
  for (let j = 1; j < 4; j++) {
    const y = toPx([0, (cfg.table.width * j) / 4])[1];
    diamond(ctx, RAIL / 2, y, 4);
    diamond(ctx, RAIL + lay.playW + RAIL / 2, y, 4);
  }

  // pockets
  for (const p of cfg.pockets) {
    const [cx, cy] = toPx(p);
    const r = p.r * SCALE * 1.25;
    ctx.fillStyle = COLORS.pocketRim;
    ctx.beginPath();
    ctx.arc(cx, cy, r + 2, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = COLORS.pocket;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();
  }

  // head string
  const hx = toPx([cfg.head_string_x, 0])[0];
  ctx.strokeStyle = COLORS.feltDark;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(hx, RAIL);
  ctx.lineTo(hx, RAIL + lay.playH);
  ctx.stroke();
}

function drawBall(
  ctx: CanvasRenderingContext2D,
  num: number,
  px: number,
  py: number,
  ballPx: number,
  isStripe: boolean,
) {
  // shadow
  ctx.fillStyle = "rgba(0,0,0,0.35)";
  ctx.beginPath();
  ctx.arc(px + 2, py + 3, ballPx, 0, Math.PI * 2);
  ctx.fill();

  const face = ballFace(num);
  if (isStripe) {
    ctx.fillStyle = "#f5f5f5";
    ctx.beginPath();
    ctx.arc(px, py, ballPx, 0, Math.PI * 2);
    ctx.fill();
    ctx.save();
    ctx.beginPath();
    ctx.arc(px, py, ballPx, 0, Math.PI * 2);
    ctx.clip();
    ctx.fillStyle = face;
    ctx.fillRect(px - ballPx, py - ballPx * 0.55, ballPx * 2, ballPx * 1.1);
    ctx.restore();
  } else {
    ctx.fillStyle = face;
    ctx.beginPath();
    ctx.arc(px, py, ballPx, 0, Math.PI * 2);
    ctx.fill();
  }

  // highlight
  ctx.fillStyle = "rgba(255,255,255,0.25)";
  ctx.beginPath();
  ctx.arc(px - ballPx * 0.3, py - ballPx * 0.35, Math.max(1.5, ballPx / 4), 0, Math.PI * 2);
  ctx.fill();

  if (num !== 0) {
    ctx.fillStyle = "#fafafa";
    ctx.beginPath();
    ctx.arc(px, py, ballPx * 0.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#141414";
    ctx.font = `bold ${Math.round(ballPx)}px system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(num), px, py + 0.5);
  }
  ctx.strokeStyle = "rgba(0,0,0,0.3)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.arc(px, py, ballPx, 0, Math.PI * 2);
  ctx.stroke();
}

function drawBalls(ctx: CanvasRenderingContext2D, s: Scene, balls: Ball[]) {
  const ballPx = s.lay!.ballPx;
  for (const b of balls) {
    if (b.state !== "on_table") continue;
    const [px, py] = toPx(b);
    drawBall(ctx, b.number, px, py, ballPx, b.is_stripe);
  }
}

function drawAnimationFrame(ctx: CanvasRenderingContext2D, s: Scene) {
  const ballPx = s.lay!.ballPx;
  const idx = Math.min(s.frameIndex, s.frames.length - 1);
  const frame = s.frames[idx];
  if (!frame) return;
  for (let i = 0; i < s.ballOrder.length; i++) {
    const xy = frame[i];
    if (!xy) continue;
    const num = s.ballOrder[i];
    const isStripe = num >= 9 && num <= 15;
    const [px, py] = toPx(xy as Vec);
    drawBall(ctx, num, px, py, ballPx, isStripe);
  }
}

function drawAim(ctx: CanvasRenderingContext2D, s: Scene) {
  const cue = cueBall(s.state!);
  if (!cue) return;
  const { points, ghost, targetDir } = traceAim(
    s.cfg!,
    s.state!.balls,
    [cue.x, cue.y],
    s.aimAngle,
  );
  if (points.length >= 2) {
    ctx.strokeStyle = COLORS.line;
    ctx.lineWidth = 2;
    ctx.beginPath();
    const p0 = toPx(points[0]);
    ctx.moveTo(p0[0], p0[1]);
    for (let i = 1; i < points.length; i++) {
      const p = toPx(points[i]);
      ctx.lineTo(p[0], p[1]);
    }
    ctx.stroke();
  }
  if (ghost) {
    const [gx, gy] = toPx(ghost);
    ctx.strokeStyle = COLORS.line;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(gx, gy, s.lay!.ballPx, 0, Math.PI * 2);
    ctx.stroke();
    if (targetDir) {
      const end: Vec = [ghost[0] + targetDir[0] * 12, ghost[1] + targetDir[1] * 12];
      const e = toPx(end);
      ctx.strokeStyle = COLORS.target;
      ctx.beginPath();
      ctx.moveTo(gx, gy);
      ctx.lineTo(e[0], e[1]);
      ctx.stroke();
    }
  }
  // cue stick
  const d: Vec = [Math.cos(s.aimAngle), Math.sin(s.aimAngle)];
  const [cx, cy] = toPx(cue);
  const gap = s.lay!.ballPx + s.power * 12 * SCALE + 4;
  const tip: Vec = [cx - d[0] * gap, cy - d[1] * gap];
  const butt: Vec = [tip[0] - d[0] * 130, tip[1] - d[1] * 130];
  ctx.strokeStyle = "#3c2814";
  ctx.lineWidth = 7;
  ctx.beginPath();
  ctx.moveTo(tip[0], tip[1]);
  ctx.lineTo(butt[0], butt[1]);
  ctx.stroke();
  ctx.strokeStyle = "#cdaa6e";
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(tip[0], tip[1]);
  ctx.lineTo(tip[0] - d[0] * 70, tip[1] - d[1] * 70);
  ctx.stroke();

  drawPowerMeter(ctx, s);
  drawSpin(ctx, s);
}

function drawPowerMeter(ctx: CanvasRenderingContext2D, s: Scene) {
  const lay = s.lay!;
  const x = 14;
  const y = RAIL;
  const w = 16;
  const h = lay.playH;
  ctx.fillStyle = COLORS.powerBg;
  roundRect(ctx, x, y, w, h, 6);
  ctx.fill();
  const fh = h * s.power;
  ctx.fillStyle = COLORS.powerFg;
  roundRect(ctx, x, y + h - fh, w, fh, 6);
  ctx.fill();
}

function drawSpin(ctx: CanvasRenderingContext2D, s: Scene) {
  const lay = s.lay!;
  const cx = lay.width - 44;
  const cy = lay.height - HUD_H / 2;
  const r = 24;
  ctx.fillStyle = "#f0f0f0";
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#888";
  ctx.lineWidth = 1;
  ctx.stroke();
  ctx.fillStyle = "#c83232";
  ctx.beginPath();
  ctx.arc(cx + s.spin[0] * (r - 5), cy - s.spin[1] * (r - 5), 5, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = COLORS.textDim;
  ctx.font = "12px system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText("spin", cx, cy - r - 8);
}

function drawPlacing(ctx: CanvasRenderingContext2D, s: Scene) {
  const cand = toTable(s.mouse);
  const ok = legalPlaceStatic(s, cand);
  const cue = cueBall(s.state!);
  if (!cue) return;
  const [cx, cy] = toPx(cue);
  ctx.strokeStyle = ok ? "#5ac85a" : "#d24646";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(cx, cy, s.lay!.ballPx + 3, 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = COLORS.text;
  ctx.font = "16px system-ui, sans-serif";
  ctx.textAlign = "left";
  ctx.fillText("place the cue ball — click a legal spot", RAIL, 18);
}

function legalPlaceStatic(s: Scene, pos: Vec): boolean {
  if (!s.cfg || !s.state) return false;
  const r = s.cfg.ball_radius;
  const { length: L, width: W } = s.cfg.table;
  if (pos[0] < r || pos[0] > L - r || pos[1] < r || pos[1] > W - r) return false;
  if (s.state.kitchen_only && pos[0] > s.cfg.head_string_x + 1e-9) return false;
  for (const b of s.state.balls) {
    if (b.is_cue || b.state !== "on_table") continue;
    if (Math.hypot(pos[0] - b.x, pos[1] - b.y) < 2 * r) return false;
  }
  return true;
}

function drawHud(ctx: CanvasRenderingContext2D, s: Scene) {
  const lay = s.lay!;
  const st = s.state;
  const y0 = RAIL * 2 + lay.playH;
  ctx.fillStyle = "#121214";
  ctx.fillRect(0, y0, lay.width, HUD_H);
  if (!st) return;

  const turn = st.current === "p1" ? "Player 1" : "Player 2";
  ctx.fillStyle = COLORS.text;
  ctx.textAlign = "left";
  ctx.font = "bold 22px system-ui, sans-serif";
  ctx.fillText(`${turn}'s turn`, 16, y0 + 30);
  ctx.font = "15px system-ui, sans-serif";
  ctx.fillStyle = COLORS.textDim;
  ctx.fillText(`P1: ${st.groups.p1}`, 16, y0 + 54);
  ctx.fillText(`P2: ${st.groups.p2}`, 150, y0 + 54);

  let msg = "";
  if (st.foul) msg = `FOUL: ${st.foul}`;
  else if (st.ball_in_hand) msg = "ball in hand" + (st.kitchen_only ? " (kitchen)" : "");
  if (msg) {
    ctx.fillStyle = COLORS.foul;
    ctx.textAlign = "right";
    ctx.font = "15px system-ui, sans-serif";
    ctx.fillText(msg, lay.width - 110, y0 + 30);
  }
}

function drawOver(ctx: CanvasRenderingContext2D, s: Scene) {
  const lay = s.lay!;
  const st = s.state!;
  ctx.fillStyle = "rgba(0,0,0,0.6)";
  ctx.fillRect(0, 0, lay.width, lay.height);
  const who = st.result === "p1_win" ? "Player 1 wins!" : "Player 2 wins!";
  ctx.fillStyle = "#fff";
  ctx.textAlign = "center";
  ctx.font = "bold 34px system-ui, sans-serif";
  ctx.fillText(who, lay.width / 2, lay.height / 2 - 16);
  ctx.font = "18px system-ui, sans-serif";
  ctx.fillStyle = "#ddd";
  ctx.fillText("press R or New game to play again", lay.width / 2, lay.height / 2 + 22);
}

function roundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}
