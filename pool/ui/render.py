"""All drawing. Reads engine state (table units) and paints pixels via theme.to_px."""

from __future__ import annotations

import math

import numpy as np
import pygame

from pool.engine import constants as C
from pool.ui import theme as T


def _diamond(surface, center, size, color):
    cx, cy = center
    pts = [(cx, cy - size), (cx + size, cy), (cx, cy + size), (cx - size, cy)]
    pygame.draw.polygon(surface, color, pts)


def draw_table(surface) -> None:
    # Wood rail background (whole window minus HUD), then the felt playing area.
    surface.fill((22, 22, 26))
    rail_rect = pygame.Rect(0, 0, T.WINDOW_W, T.PLAY_H + 2 * T.RAIL)
    pygame.draw.rect(surface, T.RAIL_WOOD, rail_rect, border_radius=18)
    pygame.draw.rect(surface, T.RAIL_WOOD_LIGHT, rail_rect, width=3, border_radius=18)

    felt = pygame.Rect(T.RAIL, T.RAIL, T.PLAY_W, T.PLAY_H)
    pygame.draw.rect(surface, T.FELT, felt)
    pygame.draw.rect(surface, T.FELT_DARK, felt, width=2)

    # Diamonds on the rails (skip the ones that would sit on a pocket).
    for i in range(1, 8):
        if i == 4:
            continue  # side pocket
        x = T.to_px((C.TABLE_LENGTH * i / 8.0, 0))[0]
        _diamond(surface, (x, T.RAIL // 2), 4, T.DIAMOND)
        _diamond(surface, (x, T.RAIL + T.PLAY_H + T.RAIL // 2), 4, T.DIAMOND)
    for j in range(1, 4):
        y = T.to_px((0, C.TABLE_WIDTH * j / 4.0))[1]
        _diamond(surface, (T.RAIL // 2, y), 4, T.DIAMOND)
        _diamond(surface, (T.RAIL + T.PLAY_W + T.RAIL // 2, y), 4, T.DIAMOND)

    # Pockets.
    for center, radius in C.POCKETS:
        cx, cy = T.to_px(center)
        rpx = int(radius * T.SCALE * 1.25)
        pygame.draw.circle(surface, T.POCKET_RIM, (cx, cy), rpx + 2)
        pygame.draw.circle(surface, T.POCKET, (cx, cy), rpx)

    # Head string (kitchen line) — subtle.
    hx = T.to_px((C.HEAD_STRING_X, 0))[0]
    pygame.draw.line(surface, T.FELT_DARK, (hx, T.RAIL), (hx, T.RAIL + T.PLAY_H), 1)


def _ball_surface(number: int, font) -> pygame.Surface:
    d = int(round(T.BALL_PX * 2)) + 2
    r = d // 2
    surf = pygame.Surface((d, d), pygame.SRCALPHA)
    face = T.ball_face_color(number)

    if T.is_stripe(number):
        pygame.draw.circle(surf, (245, 245, 245), (r, r), r - 1)
        band = pygame.Surface((d, d), pygame.SRCALPHA)
        pygame.draw.rect(band, face, pygame.Rect(0, int(r * 0.45), d, int(r * 1.1)))
        mask = pygame.Surface((d, d), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), (r, r), r - 1)
        band.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(band, (0, 0))
    else:
        pygame.draw.circle(surf, face, (r, r), r - 1)

    # subtle top highlight
    pygame.draw.circle(surf, (255, 255, 255, 60), (int(r * 0.7), int(r * 0.65)), max(2, r // 4))

    if number != C.CUE_NUMBER:
        nr = int(r * 0.5)
        pygame.draw.circle(surf, (250, 250, 250), (r, r), nr)
        txt = font.render(str(number), True, (20, 20, 20))
        surf.blit(txt, txt.get_rect(center=(r, r)))
    pygame.draw.circle(surf, (0, 0, 0, 70), (r, r), r - 1, 1)
    return surf


def draw_balls(surface, table, font) -> None:
    from pool.engine.state import BallState

    for b in table.balls:
        if b.state is not BallState.ON_TABLE:
            continue
        cx, cy = T.to_px(b.pos)
        # shadow
        sh = pygame.Surface((int(T.BALL_PX * 2 + 6), int(T.BALL_PX * 2 + 6)), pygame.SRCALPHA)
        pygame.draw.circle(sh, (0, 0, 0, 80), (sh.get_width() // 2, sh.get_height() // 2), int(T.BALL_PX))
        surface.blit(sh, (cx - sh.get_width() // 2 + 2, cy - sh.get_height() // 2 + 3))
        s = _ball_surface(b.number, font)
        surface.blit(s, (cx - s.get_width() // 2, cy - s.get_height() // 2))


def draw_aim(surface, segments, ghost_pos=None, target_dir=None) -> None:
    """Draw the cue-path polyline (+ optional ghost ball and target direction)."""
    if len(segments) >= 2:
        pts = [T.to_px(p) for p in segments]
        pygame.draw.lines(surface, T.AIM_LINE, False, pts, 2)
    if ghost_pos is not None:
        gx, gy = T.to_px(ghost_pos)
        pygame.draw.circle(surface, T.GHOST, (gx, gy), int(T.BALL_PX), 2)
        if target_dir is not None:
            end = np.array(ghost_pos) + np.array(target_dir) * 12.0
            pygame.draw.line(surface, T.TARGET_LINE, (gx, gy), T.to_px(end), 2)


def draw_cue_stick(surface, cue_pos, angle, pullback_units: float) -> None:
    """Draw the cue stick behind the cue ball, pulled back by ``pullback_units``."""
    d = np.array([math.cos(angle), math.sin(angle)])
    butt_gap = T.BALL_PX + T.px_len(pullback_units) + 4
    tip = np.array(T.to_px(cue_pos)) - d * butt_gap
    butt = tip - d * T.px_len(90.0)
    pygame.draw.line(surface, (60, 40, 20), tip, butt, 7)
    pygame.draw.line(surface, (205, 170, 110), tip, tip - d * T.px_len(70.0), 6)
    pygame.draw.line(surface, (235, 235, 235), tip, tip - d * T.px_len(4.0), 6)


def draw_power_meter(surface, power: float, font) -> None:
    x, y, w, h = 14, T.RAIL, 16, T.PLAY_H
    pygame.draw.rect(surface, T.POWER_BG, (x, y, w, h), border_radius=6)
    fill_h = int(h * max(0.0, min(1.0, power)))
    pygame.draw.rect(surface, T.POWER_FG, (x, y + h - fill_h, w, fill_h), border_radius=6)
    pygame.draw.rect(surface, (90, 90, 90), (x, y, w, h), width=1, border_radius=6)


def draw_spin_selector(surface, spin, font) -> None:
    """Cue-ball english selector in the bottom-right of the HUD."""
    cx = T.WINDOW_W - 44
    cy = T.WINDOW_H - T.HUD_H // 2
    r = 24
    pygame.draw.circle(surface, (240, 240, 240), (cx, cy), r)
    pygame.draw.circle(surface, (120, 120, 120), (cx, cy), r, 1)
    px = int(cx + spin[0] * (r - 5))
    py = int(cy - spin[1] * (r - 5))
    pygame.draw.circle(surface, (200, 50, 50), (px, py), 5)
    lbl = font.render("spin", True, T.TEXT_DIM)
    surface.blit(lbl, lbl.get_rect(center=(cx, cy - r - 9)))


def _group_label(state, player) -> str:
    from pool.engine.state import Group

    g = state.groups[player]
    return {Group.UNASSIGNED: "—", Group.SOLIDS: "solids", Group.STRIPES: "stripes"}[g]


def draw_hud(surface, state, font, big_font) -> None:
    from pool.engine.state import Player

    y0 = T.RAIL * 2 + T.PLAY_H
    pygame.draw.rect(surface, (18, 18, 20), (0, y0, T.WINDOW_W, T.HUD_H))

    turn = "Player 1" if state.current is Player.P1 else "Player 2"
    p1 = f"P1: {_group_label(state, Player.P1)}"
    p2 = f"P2: {_group_label(state, Player.P2)}"
    surface.blit(big_font.render(f"{turn}'s turn", True, T.TEXT), (16, y0 + 10))
    surface.blit(font.render(p1, True, T.TEXT_DIM), (16, y0 + 44))
    surface.blit(font.render(p2, True, T.TEXT_DIM), (150, y0 + 44))

    msg = ""
    if state.foul:
        msg = f"FOUL: {state.foul}"
    elif state.ball_in_hand:
        msg = "ball in hand" + (" (kitchen)" if state.kitchen_only else "")
    if msg:
        t = font.render(msg, True, (240, 180, 80))
        surface.blit(t, t.get_rect(midright=(T.WINDOW_W - 120, y0 + 24)))


def draw_game_over(surface, state, big_font, font) -> None:
    from pool.engine.state import Result

    overlay = pygame.Surface((T.WINDOW_W, T.WINDOW_H), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 150))
    surface.blit(overlay, (0, 0))
    who = "Player 1 wins!" if state.result is Result.P1_WIN else "Player 2 wins!"
    t = big_font.render(who, True, (255, 255, 255))
    surface.blit(t, t.get_rect(center=(T.WINDOW_W // 2, T.WINDOW_H // 2 - 18)))
    s = font.render("press R to play again, Esc to quit", True, (220, 220, 220))
    surface.blit(s, s.get_rect(center=(T.WINDOW_W // 2, T.WINDOW_H // 2 + 22)))
