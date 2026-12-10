"""Playback clock: extrapolates media time from sparse player reports."""
from __future__ import annotations

from dataclasses import dataclass

SEEK_THRESHOLD_S = 1.0


@dataclass
class PlaybackState:
    position: float
    paused: bool
    speed: float
    sub_delay: float


class PlaybackClock:
    def __init__(self) -> None:
        self._state: PlaybackState | None = None
        self._at: float = 0.0

    @property
    def state(self) -> PlaybackState | None:
        return self._state

    def media_time(self, now: float) -> float:
        st = self._state
        if st is None:
            return 0.0
        if st.paused:
            return st.position
        return st.position + (now - self._at) * st.speed

    def update(self, st: PlaybackState, now: float) -> bool:
        """Store a new report; True if it is a seek (|reported - predicted| > 1 s)."""
        is_seek = (
            self._state is not None
            and abs(st.position - self.media_time(now)) > SEEK_THRESHOLD_S
        )
        self._state = st
        self._at = now
        return is_seek
