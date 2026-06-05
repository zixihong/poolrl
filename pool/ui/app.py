"""Human-playable pool: pygame window driving the engine.

Run: ``python -m pool.ui.app``

Controls:
  • Move mouse        aim (cue rotates around the cue ball)
  • Hold & drag LMB   pull back to set power; release to shoot
  • Arrow keys        adjust spin/english (inert by default; see PhysicsConfig)
  • Ball-in-hand      move mouse to place the cue ball, click a legal spot
  • R                 restart after game over
  • Esc / window X    quit

The loop calls the same engine seam the RL env will use:
``PoolGame.apply_shot(action, record_frames=True)`` -> animate ``result.frames``.
"""

from __future__ import annotations

import math
import sys

import numpy as np
import pygame

from pool.engine import constants as C
from pool.engine.config import GameConfig, PhysicsConfig
from pool.engine.game import PoolGame
from pool.engine.state import Result, ShotAction
from pool.ui import aim as aimmod
from pool.ui import render
from pool.ui import theme as T
from pool.ui.animate import Animator

PULL_PX = 240.0  # mouse drag distance (px) for full power
SPIN_STEP = 0.1

MODE_PLACING = "placing"
MODE_AIMING = "aiming"
MODE_ANIMATING = "animating"
MODE_OVER = "over"


class PoolApp:
    def __init__(self, seed: int = 0):
        pygame.init()
        pygame.display.set_caption("Pool")
        self.screen = pygame.display.set_mode((T.WINDOW_W, T.WINDOW_H))
        self.clock = pygame.time.Clock()
        self.ball_font = pygame.font.SysFont("arial", int(T.BALL_PX), bold=True)
        self.font = pygame.font.SysFont("arial", 18)
        self.big_font = pygame.font.SysFont("arial", 30, bold=True)

        self.game = PoolGame(GameConfig(), PhysicsConfig(), seed=seed)
        self._enter_turn()

    # ---- mode transitions ------------------------------------------------- #
    def _enter_turn(self) -> None:
        self.aim_angle = 0.0
        self.power = 0.0
        self.charging = False
        self.spin = np.zeros(2)
        self.cue_from_hand = False
        self.animator = None
        st = self.game.state
        if st.result is not Result.ONGOING:
            self.mode = MODE_OVER
        elif st.ball_in_hand:
            from pool.engine.state import BallState

            cue = st.table.cue()
            cue.state = BallState.ON_TABLE  # may have been pocketed (scratch)
            # default placement: kitchen center for the break, else table center
            cue.pos = (C.HEAD_SPOT.copy() if st.kitchen_only
                       else np.array([C.TABLE_LENGTH / 2, C.TABLE_WIDTH / 2]))
            self.mode = MODE_PLACING
        else:
            self.mode = MODE_AIMING

    # ---- input ------------------------------------------------------------ #
    def _mouse_table(self):
        return T.to_table(pygame.mouse.get_pos())

    def _cue_pos(self):
        return self.game.state.table.cue().pos

    def _update_aim(self) -> None:
        m = self._mouse_table()
        d = m - self._cue_pos()
        if np.hypot(*d) > 1e-6:
            self.aim_angle = math.atan2(d[1], d[0])

    def handle_event(self, e) -> None:
        if e.type == pygame.QUIT:
            self._quit()
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self._quit()
            if e.key == pygame.K_r and self.mode == MODE_OVER:
                self.game.reset()
                self._enter_turn()
            if self.mode == MODE_AIMING:
                if e.key == pygame.K_LEFT:
                    self.spin[0] = max(-1.0, self.spin[0] - SPIN_STEP)
                elif e.key == pygame.K_RIGHT:
                    self.spin[0] = min(1.0, self.spin[0] + SPIN_STEP)
                elif e.key == pygame.K_UP:
                    self.spin[1] = min(1.0, self.spin[1] + SPIN_STEP)
                elif e.key == pygame.K_DOWN:
                    self.spin[1] = max(-1.0, self.spin[1] - SPIN_STEP)

        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.mode == MODE_PLACING:
                if self.game.placement_legal(self._mouse_table()):
                    self._cue_pos()[:] = self._mouse_table()
                    self.cue_from_hand = True
                    self.mode = MODE_AIMING
            elif self.mode == MODE_AIMING:
                self.charging = True
                self.press_pos = np.array(pygame.mouse.get_pos(), dtype=float)

        if e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.mode == MODE_AIMING:
            if self.charging:
                self.charging = False
                if self.power > 0.05:
                    self._shoot()
                else:
                    self.power = 0.0

        if e.type == pygame.MOUSEMOTION:
            if self.mode == MODE_PLACING:
                cand = self._mouse_table()
                if self.game.placement_legal(cand):
                    self._cue_pos()[:] = cand
            elif self.mode == MODE_AIMING:
                if self.charging:
                    dist = np.hypot(*(np.array(pygame.mouse.get_pos()) - self.press_pos))
                    self.power = float(min(1.0, dist / PULL_PX))
                else:
                    self._update_aim()

    # ---- shooting / animation -------------------------------------------- #
    def _shoot(self) -> None:
        cue_pos = tuple(self._cue_pos()) if self.cue_from_hand else None
        action = ShotAction(
            angle=self.aim_angle,
            power=self.power,
            spin=(float(self.spin[0]), float(self.spin[1])),
            cue_ball_pos=cue_pos,
        )
        result, _ = self.game.apply_shot(action, record_frames=True)
        self.animator = Animator(result, frames_per_step=2)
        self.mode = MODE_ANIMATING

    def _update_animation(self) -> None:
        if self.animator is None or self.animator.done:
            self._enter_turn()
        else:
            self.animator.advance()

    # ---- draw ------------------------------------------------------------- #
    def draw(self) -> None:
        render.draw_table(self.screen)
        st = self.game.state

        if self.mode == MODE_ANIMATING and self.animator is not None:
            self.animator.draw(self.screen, self.ball_font)
        else:
            render.draw_balls(self.screen, st.table, self.ball_font)

        if self.mode == MODE_AIMING:
            pts, ghost, tdir = aimmod.trace(st.table, self._cue_pos(), self.aim_angle)
            render.draw_aim(self.screen, pts, ghost, tdir)
            render.draw_cue_stick(self.screen, self._cue_pos(), self.aim_angle, self.power * 12.0)
            render.draw_power_meter(self.screen, self.power, self.font)
            render.draw_spin_selector(self.screen, self.spin, self.font)
        elif self.mode == MODE_PLACING:
            cand = self._mouse_table()
            ok = self.game.placement_legal(cand)
            cx, cy = T.to_px(self._cue_pos())
            color = (90, 200, 90) if ok else (210, 70, 70)
            pygame.draw.circle(self.screen, color, (cx, cy), int(T.BALL_PX) + 3, 2)
            hint = self.font.render("place the cue ball — click a legal spot", True, T.TEXT)
            self.screen.blit(hint, (T.RAIL, 8))

        render.draw_hud(self.screen, st, self.font, self.big_font)
        if self.mode == MODE_OVER:
            render.draw_game_over(self.screen, st, self.big_font, self.font)

        pygame.display.flip()

    # ---- loop ------------------------------------------------------------- #
    def run(self) -> None:
        while True:
            for e in pygame.event.get():
                self.handle_event(e)
            if self.mode == MODE_ANIMATING:
                self._update_animation()
            self.draw()
            self.clock.tick(60)

    def _quit(self) -> None:
        pygame.quit()
        sys.exit(0)


def main() -> int:
    PoolApp(seed=0).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
