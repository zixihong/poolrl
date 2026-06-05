"""Small helper for accumulating an ordered event log during a shot.

The event *types* and payload live in ``state.py`` (so they can be imported
without pulling in the simulator). This module only provides the recorder the
physics loop uses to append events with the current sim time.
"""

from __future__ import annotations

from typing import Optional

from pool.engine.state import Event, EventType


class EventRecorder:
    def __init__(self) -> None:
        self.events: list[Event] = []

    def add(
        self,
        type: EventType,
        t: float,
        a: int,
        b: Optional[int] = None,
        pocket: Optional[int] = None,
    ) -> Event:
        ev = Event(type=type, t=t, a=a, b=b, pocket=pocket)
        self.events.append(ev)
        return ev
