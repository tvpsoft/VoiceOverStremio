from voiceover.clock import PlaybackClock, PlaybackState
from voiceover.planner import Decision, Planner
from voiceover.subs.parse import Cue


def st(pos, paused=False, speed=1.0, delay=0.0):
    return PlaybackState(position=pos, paused=paused, speed=speed, sub_delay=delay)


def cue(i, start, end=None):
    return Cue(index=i, start=start, end=end if end is not None else start + 2, text=f"c{i}")


def ready_all(d=1.0):
    return lambda i: d


def test_clock_extrapolates_with_speed():
    c = PlaybackClock()
    c.update(st(10, speed=1.5), now=100.0)
    assert c.media_time(102.0) == 13.0


def test_clock_paused_freezes():
    c = PlaybackClock()
    c.update(st(10, paused=True), now=100.0)
    assert c.media_time(105.0) == 10


def test_clock_before_update_is_zero():
    assert PlaybackClock().media_time(5.0) == 0.0
    assert PlaybackClock().state is None


def test_clock_detects_seek():
    c = PlaybackClock()
    assert c.update(st(10), now=100.0) is False
    assert c.update(st(40), now=102.0) is True  # predicted 12
    c2 = PlaybackClock()
    c2.update(st(10), now=100.0)
    assert c2.update(st(12.2), now=102.0) is False


def test_clock_speed_change_not_seek():
    c = PlaybackClock()
    c.update(st(10), now=100.0)
    assert c.update(st(12, speed=2.0), now=102.0) is False


def test_plays_due_ready_cue():
    p = Planner([cue(0, 10)], 2.0)
    assert p.tick(10.0, 0.0, 0.0, ready_all()) == [Decision(0, "play")]


def test_skips_not_ready():
    p = Planner([cue(0, 10)], 2.0)
    assert p.tick(10.0, 0.0, 0.0, lambda i: None) == [Decision(0, "skip")]


def test_skips_when_late_over_2s():
    p = Planner([cue(0, 10)], 2.0)
    assert p.tick(12.5, 0.0, 0.0, ready_all()) == [Decision(0, "skip")]


def test_waits_while_voice_busy_then_plays():
    p = Planner([cue(0, 10.5)], 2.0)
    assert p.tick(10.6, 0.0, 11.0, ready_all()) == []
    assert p.tick(11.0, 0.0, 11.0, ready_all()) == [Decision(0, "play")]


def test_skips_when_queue_lag_exceeds():
    p = Planner([cue(0, 10.5)], 2.0)
    assert p.tick(10.6, 0.0, 13.0, ready_all()) == [Decision(0, "skip")]


def test_sub_delay_shifts():
    p = Planner([cue(0, 10)], 2.0)
    assert p.tick(11.0, 1.5, 0.0, ready_all()) == []
    assert p.next_due(11.0, 1.5) == 11.5
    assert p.tick(11.5, 1.5, 0.0, ready_all()) == [Decision(0, "play")]
    assert p.next_due(11.5, 1.5) is None


def test_seek_drops_pending_and_stops_voice():
    # planner part only; voice stop is the controller's job
    cues = [cue(i, s) for i, s in enumerate([60, 70, 80, 90, 100, 110])]
    p = Planner(cues, 2.0)
    p.reset(100)
    got = p.tick(100.1, 0.0, 0.0, ready_all())
    assert [d.cue_index for d in got] == [4]
    assert all(cues[d.cue_index].start >= 100 for d in got)
    # backward seek: cues between 50 and 100 become pending again
    p.reset(50)
    assert p.next_due(50, 0.0) == 60
    got = p.tick(70.0, 0.0, 0.0, ready_all())
    assert got == [Decision(0, "skip"), Decision(1, "play")]  # 0 is >2 s late


def test_overlapping_cues_in_order():
    p = Planner([cue(0, 10), cue(1, 10)], 2.0)
    assert p.tick(10.0, 0.0, 0.0, ready_all(1.5)) == [Decision(0, "play")]
    # second waits for voice (free at 11.5, lag 1.5 <= 2)
    assert p.next_due(10.0, 0.0) == 10
    assert p.tick(11.5, 0.0, 11.5, ready_all(1.0)) == [Decision(1, "play")]


def test_overlapping_second_skipped_if_voice_too_long():
    p = Planner([cue(0, 10), cue(1, 10)], 2.0)
    assert p.tick(10.0, 0.0, 0.0, ready_all(5.0)) == [
        Decision(0, "play"),
        Decision(1, "skip"),
    ]
