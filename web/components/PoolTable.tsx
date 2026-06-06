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
import { COLORS, RAIL, SCALE, ballFace, layout, toPx, toTable } from "@/lib/theme";

const PULL_PX = 220; // drag distance for full power (felt drag)
const FRAME_STEP = 2; // animation playback speed (frames per tick)
const TAP_PX = 7; // movement under this is a tap, not a drag

type Mode = "loading" | "placing" | "aiming" | "animating" | "over";

interface Scene {
  cfg: Config | null;
  lay: ReturnType<typeof layout> | null;
  gameId: string;
  state: GameState | null;
  mode: Mode;
  aimAngle: number;
  locked: boolean; // aim direction frozen — ready to charge power
  power: number;
  charging: boolean;
  pressPx: Vec;
  moved: number; // px traveled since press (tap vs drag)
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
    locked: false,
    power: 0,
    charging: false,
    pressPx: [0, 0],
    moved: 0,
    spin: [0, 0],
    cueFromHand: false,
    frames: [],
    ballOrder: [],
    frameIndex: 0,
    pendingState: null,
    mouse: [0, 0],
    busy: false,
  });

  // chrome state (HTML overlays read these; canvas reads sceneRef)
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [err, setErr] = useState("");
  const [uiMode, setUiMode] = useState<Mode>("loading");
  const [locked, setLockedUi] = useState(false);
  const [power, setPowerUi] = useState(0);
  const [spin, setSpinUi] = useState<Vec>([0, 0]);
  const [spinOpen, setSpinOpen] = useState(false);
  const [current, setCurrent] = useState<"p1" | "p2">("p1");
  const [result, setResult] = useState<GameState["result"]>("ongoing");
  const [groups, setGroups] = useState<{ p1: string; p2: string }>({ p1: "open", p2: "open" });
  const [foul, setFoul] = useState<string | null>(null);
  const [ballInHand, setBallInHand] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [dims, setDims] = useState({ w: 377, h: 702 });

  function syncChrome() {
    const s = sceneRef.current;
    setUiMode(s.mode);
    setLockedUi(s.locked);
    setPowerUi(s.power);
    setSpinUi([s.spin[0], s.spin[1]]);
    if (s.state) {
      setCurrent(s.state.current);
      setResult(s.state.result);
      setGroups(s.state.groups);
      setFoul(s.state.foul);
      setBallInHand(s.state.ball_in_hand);
    }
  }

  // ---- turn lifecycle --------------------------------------------------- //
  function enterTurn(state: GameState) {
    const s = sceneRef.current;
    s.state = state;
    s.aimAngle = 0;
    s.locked = false;
    s.power = 0;
    s.charging = false;
    s.spin = [0, 0];
    s.cueFromHand = false;
    s.frames = [];
    s.frameIndex = 0;
    setSpinOpen(false);
    if (state.result !== "ongoing") {
      s.mode = "over";
    } else if (state.ball_in_hand) {
      const cue = cueBall(state);
      if (cue) {
        cue.state = "on_table";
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
    syncChrome();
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
    if (!s.state || s.busy || s.power <= 0.05) return;
    const cue = cueBall(s.state);
    const input = {
      angle: s.aimAngle,
      power: s.power,
      spin: [s.spin[0], s.spin[1]] as Vec,
      cue_ball_pos: s.cueFromHand && cue ? ([cue.x, cue.y] as Vec) : null,
    };
    s.busy = true;
    try {
      const { shot, state } = await takeShot(s.gameId, input);
      s.frames = shot.frames;
      s.ballOrder = shot.ball_order;
      s.frameIndex = 0;
      s.pendingState = state;
      s.mode = "animating";
      s.charging = false;
      s.power = 0;
      s.locked = false;
      syncChrome();
    } catch (e) {
      setErr(String(e));
    } finally {
      s.busy = false;
    }
  }

  async function doNewGame() {
    const s = sceneRef.current;
    setMenuOpen(false);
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

  // ---- power control (left slider + felt drag) -------------------------- //
  function setPower(p: number) {
    const s = sceneRef.current;
    s.power = Math.max(0, Math.min(1, p));
    setPowerUi(s.power);
  }

  // ---- mount ------------------------------------------------------------ //
  useEffect(() => {
    let cancelled = false;
    let raf = 0;
    const canvas = canvasRef.current;
    if (!canvas) return;

    const localPx = (e: PointerEvent): Vec => {
      const rect = canvas.getBoundingClientRect();
      return [e.clientX - rect.left, e.clientY - rect.top];
    };

    const onMove = (e: PointerEvent) => {
      const s = sceneRef.current;
      const px = localPx(e);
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
        return;
      }
      if (s.mode !== "aiming") return;
      if (s.charging) {
        // dragging on the felt to build power
        s.moved = Math.hypot(px[0] - s.pressPx[0], px[1] - s.pressPx[1]);
        setPower(s.moved / PULL_PX);
      } else if (!s.locked) {
        // free-aim: point the cue from the cue ball toward the cursor
        const cue = cueBall(s.state);
        if (cue) {
          const t = toTable(px);
          const dx = t[0] - cue.x;
          const dy = t[1] - cue.y;
          if (Math.hypot(dx, dy) > 1e-6) s.aimAngle = Math.atan2(dy, dx);
        }
      }
    };

    const onDown = (e: PointerEvent) => {
      const s = sceneRef.current;
      if (!s.state) return;
      const px = localPx(e);
      s.pressPx = px;
      s.moved = 0;
      if (s.mode === "placing") return; // placement happens on up (tap)
      if (s.mode === "aiming") {
        canvas.setPointerCapture(e.pointerId);
        if (s.locked) s.charging = true; // locked → start charging power
      }
    };

    const onUp = (e: PointerEvent) => {
      const s = sceneRef.current;
      if (!s.state) return;
      const px = localPx(e);
      const moved = Math.hypot(px[0] - s.pressPx[0], px[1] - s.pressPx[1]);
      if (s.mode === "placing") {
        if (moved < TAP_PX && legalPlace(toTable(px))) {
          s.cueFromHand = true;
          s.mode = "aiming";
          s.locked = false;
          syncChrome();
        }
        return;
      }
      if (s.mode !== "aiming") return;
      if (s.charging) {
        s.charging = false;
        if (s.power > 0.05) {
          shoot();
        } else {
          // a tap while locked → unlock to re-aim
          s.locked = false;
          setPower(0);
          syncChrome();
        }
      } else if (moved < TAP_PX) {
        // tap on felt while unlocked → lock the aim
        s.locked = true;
        syncChrome();
      }
    };

    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointerup", onUp);
    canvas.addEventListener("contextmenu", (ev) => ev.preventDefault());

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
        setDims({ w: lay.width, h: lay.height });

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
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointerup", onUp);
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
  }

  // ---- HTML control handlers -------------------------------------------- //
  const sliderRef = useRef<HTMLDivElement>(null);
  function sliderPower(clientY: number): number {
    const el = sliderRef.current;
    if (!el) return 0;
    const r = el.getBoundingClientRect();
    return (clientY - r.top) / r.height;
  }
  function onSliderDown(e: React.PointerEvent) {
    const s = sceneRef.current;
    if (s.mode !== "aiming") return;
    s.locked = true;
    s.charging = true;
    setLockedUi(true);
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
    setPower(sliderPower(e.clientY));
  }
  function onSliderMove(e: React.PointerEvent) {
    const s = sceneRef.current;
    if (!s.charging) return;
    setPower(sliderPower(e.clientY));
  }
  function onSliderUp() {
    const s = sceneRef.current;
    if (!s.charging) return;
    s.charging = false;
    if (s.power > 0.05) shoot();
    else {
      s.locked = false;
      setLockedUi(false);
      setPower(0);
    }
  }

  function setSpin(v: Vec) {
    const s = sceneRef.current;
    s.spin = [Math.max(-1, Math.min(1, v[0])), Math.max(-1, Math.min(1, v[1]))];
    setSpinUi([s.spin[0], s.spin[1]]);
  }

  const aimable = uiMode === "aiming";
  const showWaiting = uiMode === "animating";

  return (
    <div className="stage" style={{ maxWidth: dims.w + 168 }}>
      {/* top: avatars */}
      <div className="avatars" style={{ width: dims.w }}>
        <Avatar name="You" emoji="🙂" active={current === "p1"} side="left" />
        <Avatar name="" emoji="😎" active={current === "p2"} side="right" />
      </div>

      <div className="play-row" style={{ height: dims.h }}>
        {/* left gutter: power slider with cue stick (off the table) */}
        <div className="rail-side">
          <div
            ref={sliderRef}
            className={`power-rail ${aimable ? "" : "disabled"}`}
            onPointerDown={onSliderDown}
            onPointerMove={onSliderMove}
            onPointerUp={onSliderUp}
          >
            <div className="cue-stick" style={{ top: `calc(${power * 100}% - 8px)` }} />
          </div>
        </div>

        {/* table */}
        <div className="table-wrap" style={{ width: dims.w, height: dims.h }}>
          <canvas ref={canvasRef} />

          {showWaiting && (
            <div className="banner">WAITING FOR OPPONENT…</div>
          )}

          {uiMode === "over" && (
            <div className="overlay">
              <div className="big">
                {result === "p1_win" ? "You win!" : result === "p2_win" ? "Opponent wins!" : ""}
              </div>
              <button className="pill" onClick={doNewGame}>
                Play again
              </button>
            </div>
          )}

          {spinOpen && (
            <SpinOverlay
              spin={spin}
              onChange={setSpin}
              onClose={() => setSpinOpen(false)}
            />
          )}

          {status !== "ready" && (
            <div className="overlay">
              <div className="big">
                {status === "error" ? "Backend offline" : "Connecting…"}
              </div>
              {status === "error" && <div className="small">{err || "start the API on :8000"}</div>}
            </div>
          )}
        </div>

        {/* right gutter: spin / english button (off the table) */}
        <div className="spin-side">
          <button
            className="spin-btn"
            disabled={!aimable}
            onClick={() => setSpinOpen((o) => !o)}
            title="english / spin"
          >
            <span
              className="spin-dot"
              style={{
                left: `calc(50% + ${spin[0] * 14}px)`,
                top: `calc(50% - ${spin[1] * 14}px)`,
              }}
            />
          </button>
        </div>
      </div>

      {/* bottom: gear + status + help */}
      <div className="bottom-bar" style={{ width: dims.w }}>
        <button className="round" onClick={() => setMenuOpen((o) => !o)}>
          ⚙
        </button>
        <div className="turn-pill">
          {result !== "ongoing"
            ? "Game over"
            : ballInHand
              ? "Ball in hand"
              : foul
                ? `Foul: ${foul}`
                : aimable
                  ? locked
                    ? "Pull the cue to shoot"
                    : "Tap the table to lock your aim"
                  : uiMode === "placing"
                    ? "Tap a legal spot to place the cue ball"
                    : ""}
        </div>
        <button className="round" onClick={() => setMenuOpen((o) => !o)}>
          ?
        </button>
      </div>

      {menuOpen && (
        <div className="menu">
          <div className="menu-row">
            P1: {groups.p1} · P2: {groups.p2}
          </div>
          <button className="pill" onClick={doNewGame}>
            New game
          </button>
          <div className="menu-help">
            Move to aim · tap the felt to lock the aim · pull the cue stick on the
            left for power, release to shoot · tap the cue-ball button for spin.
          </div>
          <button className="pill ghost" onClick={() => setMenuOpen(false)}>
            Close
          </button>
        </div>
      )}
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Avatar chrome
// --------------------------------------------------------------------------- //
function Avatar({
  name,
  emoji,
  active,
  side,
}: {
  name: string;
  emoji: string;
  active: boolean;
  side: "left" | "right";
}) {
  return (
    <div className={`avatar ${side} ${active ? "active" : ""}`}>
      {name && <div className="avatar-name">{name}</div>}
      <div className="avatar-face">{emoji}</div>
      <div className={`turn-ring ${active ? "on" : ""}`} />
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Spin overlay — the enlarged cue ball; drag the contact point.
// --------------------------------------------------------------------------- //
function SpinOverlay({
  spin,
  onChange,
  onClose,
}: {
  spin: Vec;
  onChange: (v: Vec) => void;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const dragging = useRef(false);

  function fromEvent(clientX: number, clientY: number) {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const cx = r.left + r.width / 2;
    const cy = r.top + r.height / 2;
    const rad = r.width / 2;
    let nx = (clientX - cx) / rad;
    let ny = -(clientY - cy) / rad;
    const m = Math.hypot(nx, ny);
    if (m > 1) {
      nx /= m;
      ny /= m;
    }
    onChange([nx, ny]);
  }

  return (
    <div className="spin-overlay" onPointerDown={onClose}>
      <div
        ref={ref}
        className="spin-ball"
        onPointerDown={(e) => {
          e.stopPropagation();
          dragging.current = true;
          (e.target as HTMLElement).setPointerCapture(e.pointerId);
          fromEvent(e.clientX, e.clientY);
        }}
        onPointerMove={(e) => {
          if (dragging.current) fromEvent(e.clientX, e.clientY);
        }}
        onPointerUp={() => {
          dragging.current = false;
        }}
      >
        <span className="spin-cross-h" />
        <span className="spin-cross-v" />
        <span
          className="spin-contact"
          style={{
            left: `calc(50% + ${spin[0] * 42}%)`,
            top: `calc(50% - ${spin[1] * 42}%)`,
          }}
        />
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------- //
// Canvas drawing helpers (pure; operate on ctx + scene)
// --------------------------------------------------------------------------- //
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

function diamond(ctx: CanvasRenderingContext2D, cx: number, cy: number, size: number) {
  ctx.beginPath();
  ctx.moveTo(cx, cy - size);
  ctx.lineTo(cx + size, cy);
  ctx.lineTo(cx, cy + size);
  ctx.lineTo(cx - size, cy);
  ctx.closePath();
  ctx.fill();
}

const CD = 8; // cushion depth (px)
const CAP = 7; // cream jaw cap length (px)
const GAP_C = 4.2; // corner pocket gap (table units)
const GAP_S = 3.4; // side pocket gap (table units)

function drawTable(ctx: CanvasRenderingContext2D, s: Scene) {
  const cfg = s.cfg!;
  const lay = s.lay!;
  ctx.clearRect(0, 0, lay.width, lay.height);

  // wood frame
  const wg = ctx.createLinearGradient(0, 0, lay.width, lay.height);
  wg.addColorStop(0, COLORS.woodLight);
  wg.addColorStop(0.5, COLORS.wood);
  wg.addColorStop(1, COLORS.woodDark);
  ctx.fillStyle = wg;
  roundRect(ctx, 0, 0, lay.width, lay.height, 30);
  ctx.fill();

  // felt
  const fx = RAIL;
  const fy = RAIL;
  ctx.save();
  roundRect(ctx, fx, fy, lay.playW, lay.playH, 10);
  ctx.clip();
  const fg = ctx.createRadialGradient(
    fx + lay.playW / 2,
    fy + lay.playH / 2,
    20,
    fx + lay.playW / 2,
    fy + lay.playH / 2,
    Math.max(lay.playW, lay.playH) * 0.75,
  );
  fg.addColorStop(0, COLORS.feltLight);
  fg.addColorStop(1, COLORS.felt);
  ctx.fillStyle = fg;
  ctx.fillRect(fx, fy, lay.playW, lay.playH);

  // head string (kitchen line)
  const hy = toPx([cfg.head_string_x, 0])[1];
  ctx.strokeStyle = COLORS.feltLine;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(fx, hy);
  ctx.lineTo(fx + lay.playW, hy);
  ctx.stroke();
  ctx.restore();

  drawCushions(ctx, cfg);
  drawPockets(ctx, cfg);
  drawDiamonds(ctx, cfg, lay);
}

// Green cushions running along each rail, broken at the pockets, with cream
// "jaw" caps at the ends near each pocket mouth.
function drawCushions(ctx: CanvasRenderingContext2D, cfg: Config) {
  const L = cfg.table.length;
  const W = cfg.table.width;

  const bar = (x: number, y: number, w: number, h: number) => {
    ctx.fillStyle = COLORS.feltDark;
    roundRect(ctx, x, y, w, h, 3);
    ctx.fill();
  };
  const cap = (x: number, y: number, w: number, h: number) => {
    ctx.fillStyle = COLORS.jaw;
    roundRect(ctx, x, y, w, h, 2);
    ctx.fill();
    ctx.fillStyle = COLORS.jawShade;
    roundRect(ctx, x, y + h - 2, w, 2, 1);
    ctx.fill();
  };

  // vertical edges (long rails): left ty=0, right ty=W
  for (const ty of [0, W]) {
    const edgeX = toPx([0, ty])[0];
    const inward = ty === 0 ? 1 : -1;
    const x = inward === 1 ? edgeX : edgeX - CD;
    // two segments: corner..side and side..corner (in table-x)
    const segs: [number, number][] = [
      [GAP_C, L / 2 - GAP_S],
      [L / 2 + GAP_S, L - GAP_C],
    ];
    for (const [a, b] of segs) {
      const yA = toPx([a, ty])[1];
      const yB = toPx([b, ty])[1];
      const top = Math.min(yA, yB);
      const bot = Math.max(yA, yB);
      bar(x, top + CAP, CD, bot - top - 2 * CAP);
      cap(x, top, CD, CAP);
      cap(x, bot - CAP, CD, CAP);
    }
  }

  // horizontal edges (short rails): top tx=L, bottom tx=0
  for (const tx of [L, 0]) {
    const edgeY = toPx([tx, 0])[1];
    const inward = tx === L ? 1 : -1; // felt is below the top rail, above the bottom
    const y = inward === 1 ? edgeY : edgeY - CD;
    const xA = toPx([tx, GAP_C])[0];
    const xB = toPx([tx, W - GAP_C])[0];
    const left = Math.min(xA, xB);
    const right = Math.max(xA, xB);
    bar(left + CAP, y, right - left - 2 * CAP, CD);
    cap(left, y, CAP, CD);
    cap(right - CAP, y, CAP, CD);
  }
}

function drawPockets(ctx: CanvasRenderingContext2D, cfg: Config) {
  for (const p of cfg.pockets) {
    const [cx, cy] = toPx(p);
    const corner = (p.x === 0 || p.x === cfg.table.length) && (p.y === 0 || p.y === cfg.table.width);
    const r = (corner ? 1.7 : 1.5) * cfg.ball_radius * SCALE;
    ctx.fillStyle = COLORS.pocket;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawDiamonds(
  ctx: CanvasRenderingContext2D,
  cfg: Config,
  lay: ReturnType<typeof layout>,
) {
  ctx.fillStyle = COLORS.diamond;
  const L = cfg.table.length;
  const W = cfg.table.width;
  // along the long (vertical) rails: 3 per side (skip the side pocket at 1/2)
  for (let i = 1; i < 8; i++) {
    if (i === 4) continue;
    const y = toPx([(L * i) / 8, 0])[1];
    diamond(ctx, RAIL / 2, y, 3);
    diamond(ctx, RAIL + lay.playW + RAIL / 2, y, 3);
  }
  // along the short (horizontal) rails: 3 per side
  for (let j = 1; j < 4; j++) {
    const x = toPx([0, (W * j) / 4])[0];
    diamond(ctx, x, RAIL / 2, 3);
    diamond(ctx, x, RAIL + lay.playH + RAIL / 2, 3);
  }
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
  ctx.arc(px + 1.5, py + 2.5, ballPx, 0, Math.PI * 2);
  ctx.fill();

  const face = ballFace(num);
  if (isStripe) {
    ctx.fillStyle = "#f4f1ea";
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

  // number circle
  if (num !== 0) {
    ctx.fillStyle = "#fbfbfb";
    ctx.beginPath();
    ctx.arc(px, py, ballPx * 0.52, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#161616";
    ctx.font = `bold ${Math.round(ballPx * 0.95)}px system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(num), px, py + 0.5);
  }

  // glossy highlight
  const hl = ctx.createRadialGradient(
    px - ballPx * 0.35,
    py - ballPx * 0.4,
    1,
    px - ballPx * 0.35,
    py - ballPx * 0.4,
    ballPx * 1.1,
  );
  hl.addColorStop(0, "rgba(255,255,255,0.55)");
  hl.addColorStop(0.5, "rgba(255,255,255,0.0)");
  ctx.fillStyle = hl;
  ctx.beginPath();
  ctx.arc(px, py, ballPx, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = "rgba(0,0,0,0.25)";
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
  const ballPx = s.lay!.ballPx;
  const { points, ghost, targetDir } = traceAim(
    s.cfg!,
    s.state!.balls,
    [cue.x, cue.y],
    s.aimAngle,
  );

  // aim line
  if (points.length >= 2) {
    ctx.strokeStyle = COLORS.line;
    ctx.lineWidth = 2;
    ctx.setLineDash(s.locked ? [] : [7, 6]);
    ctx.beginPath();
    const p0 = toPx(points[0]);
    ctx.moveTo(p0[0], p0[1]);
    for (let i = 1; i < points.length; i++) {
      const p = toPx(points[i]);
      ctx.lineTo(p[0], p[1]);
    }
    ctx.stroke();
    ctx.setLineDash([]);
  }

  // ghost ball + target direction
  if (ghost) {
    const [gx, gy] = toPx(ghost);
    ctx.strokeStyle = "rgba(255,255,255,0.85)";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(gx, gy, ballPx, 0, Math.PI * 2);
    ctx.stroke();
    if (targetDir) {
      const end: Vec = [ghost[0] + targetDir[0] * 10, ghost[1] + targetDir[1] * 10];
      const e = toPx(end);
      ctx.strokeStyle = COLORS.target;
      ctx.beginPath();
      ctx.moveTo(gx, gy);
      ctx.lineTo(e[0], e[1]);
      ctx.stroke();
    }
  }

  // cue stick behind the cue ball, pulled back by power
  const [cx, cy] = toPx(cue);
  const p1 = toPx([cue.x + Math.cos(s.aimAngle), cue.y + Math.sin(s.aimAngle)]);
  let dx = p1[0] - cx;
  let dy = p1[1] - cy;
  const dm = Math.hypot(dx, dy) || 1;
  dx /= dm;
  dy /= dm;
  const gap = ballPx + 6 + s.power * 70;
  const tip: Vec = [cx - dx * gap, cy - dy * gap];
  const butt: Vec = [tip[0] - dx * 150, tip[1] - dy * 150];
  ctx.lineCap = "round";
  ctx.strokeStyle = COLORS.cueStickDark;
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(tip[0] - dx * 70, tip[1] - dy * 70);
  ctx.lineTo(butt[0], butt[1]);
  ctx.stroke();
  ctx.strokeStyle = COLORS.cueStick;
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(tip[0], tip[1]);
  ctx.lineTo(tip[0] - dx * 70, tip[1] - dy * 70);
  ctx.stroke();
  ctx.strokeStyle = COLORS.cueTip;
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(tip[0], tip[1]);
  ctx.lineTo(tip[0] + dx * 4, tip[1] + dy * 4);
  ctx.stroke();
  ctx.lineCap = "butt";

  // aim handle on the cue ball (the little ring + ticks)
  ctx.strokeStyle = "rgba(255,255,255,0.9)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(cx, cy, ballPx + 3, 0, Math.PI * 2);
  ctx.stroke();
}

function drawPlacing(ctx: CanvasRenderingContext2D, s: Scene) {
  const cand = toTable(s.mouse);
  const ok = legalPlaceStatic(s, cand);
  const cue = cueBall(s.state!);
  if (!cue) return;
  const [cx, cy] = toPx(cue);
  drawBall(ctx, 0, cx, cy, s.lay!.ballPx, false);
  ctx.strokeStyle = ok ? "#7ee07e" : "#e05a5a";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(cx, cy, s.lay!.ballPx + 4, 0, Math.PI * 2);
  ctx.stroke();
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
