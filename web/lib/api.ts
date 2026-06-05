// Thin client for the Python pool engine API.

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export type Vec = [number, number];

export interface Ball {
  number: number;
  x: number;
  y: number;
  state: "on_table" | "pocketed" | "off_table";
  group: "solids" | "stripes" | null;
  is_cue: boolean;
  is_stripe: boolean;
}

export interface GameState {
  phase: "break" | "open" | "playing" | "game_over";
  current: "p1" | "p2";
  result: "ongoing" | "p1_win" | "p2_win";
  groups: { p1: string; p2: string };
  ball_in_hand: boolean;
  kitchen_only: boolean;
  foul: string | null;
  balls: Ball[];
}

export interface Config {
  table: { length: number; width: number };
  ball_radius: number;
  head_string_x: number;
  pockets: { x: number; y: number; r: number }[];
  cushions: { a: Vec; b: Vec; n: Vec }[];
  solids: number[];
  stripes: number[];
  eight: number;
  cue: number;
}

export interface Shot {
  ball_order: number[];
  frames: (Vec | null)[][];
  pocketed: number[];
  first_contact: number | null;
  cue_scratched: boolean;
  balls_off_table: number[];
}

async function jpost(path: string, body: unknown) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json();
}

export async function getConfig(): Promise<Config> {
  const res = await fetch(`${API_BASE}/api/config`);
  if (!res.ok) throw new Error(`config ${res.status}`);
  return res.json();
}

export async function newGame(seed?: number): Promise<{ id: string; state: GameState }> {
  return jpost("/api/games", { seed });
}

export async function resetGame(id: string, seed?: number): Promise<{ state: GameState }> {
  return jpost(`/api/games/${id}/reset`, { seed });
}

export interface ShotInput {
  angle: number;
  power: number;
  spin: Vec;
  cue_ball_pos: Vec | null;
}

export async function takeShot(
  id: string,
  input: ShotInput,
): Promise<{ shot: Shot; state: GameState }> {
  return jpost(`/api/games/${id}/shot`, input);
}
