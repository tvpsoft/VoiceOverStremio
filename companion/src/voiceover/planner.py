"""Cue planner: decides which cues to play or skip as media time advances."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from voiceover.subs.parse import Cue


@dataclass(frozen=True)
class Decision:
    cue_index: int
    action: Literal["play", "skip"]


class Planner:
    """Cues must be sorted by start. A cursor marks the first unhandled cue."""

    def __init__(self, cues: list[Cue], max_lag_s: float) -> None:
        self._cues = cues
        self._max_lag = max_lag_s
        self._cursor = 0

    def reset(self, media_time: float) -> None:
        """Move cursor to the first cue with raw ``start >= media_time``.

        Works for forward and backward seeks. sub_delay is NOT applied here;
        tick/next_due use ``eff = start + sub_delay``.
        """
        self._cursor = len(self._cues)
        for i, c in enumerate(self._cues):
            if c.start >= media_time:
                self._cursor = i
                break

    def tick(
        self,
        t: float,
        sub_delay: float,
        voice_free_at: float,
        ready: Callable[[int], float | None],
    ) -> list[Decision]:
        out: list[Decision] = []
        while self._cursor < len(self._cues):
            cue = self._cues[self._cursor]
            eff = cue.start + sub_delay
            if eff > t:
                break
            d = ready(cue.index)
            if d is None or t - eff > self._max_lag:
                out.append(Decision(cue.index, "skip"))
            elif voice_free_at > t:
                if voice_free_at - eff > self._max_lag:
                    out.append(Decision(cue.index, "skip"))
                else:
                    break  # wait for the voice to free up
            else:
                out.append(Decision(cue.index, "play"))
                voice_free_at = t + d
            self._cursor += 1
        return out

    def next_due(self, t: float, sub_delay: float) -> float | None:
        if self._cursor >= len(self._cues):
            return None
        return self._cues[self._cursor].start + sub_delay
