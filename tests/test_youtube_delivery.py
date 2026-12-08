"""Проверка метрик и вердиктов YouTube-доставки (без браузера)."""
from core import youtube_delivery as yd


def _samples(times, ahead=10.0, paused=False, h=720):
    return [{"ts": float(i), "t": float(t), "ahead": ahead,
             "paused": paused, "h": h} for i, t in enumerate(times)]


def test_parse_video_id() -> None:
    assert yd.parse_video_id("https://www.youtube.com/watch?v=-Td4It4H_Uc") == "-Td4It4H_Uc"
    assert yd.parse_video_id("https://youtu.be/-Td4It4H_Uc?t=10") == "-Td4It4H_Uc"
    assert yd.parse_video_id("https://www.youtube.com/shorts/-Td4It4H_Uc") == "-Td4It4H_Uc"
    assert yd.parse_video_id("https://example.com/watch?v=-Td4It4H_Uc") is None
    assert yd.parse_video_id("not a url") is None
    # Обрезанный shorts-id и %0A в query не должны давать чужой ролик.
    assert yd.parse_video_id("https://www.youtube.com/shorts/abcdefghijkl") is None
    assert yd.parse_video_id(
        "https://www.youtube.com/watch?v=abcdefghijk%0A") is None


def test_stable_verdict() -> None:
    m = yd.compute_metrics(_samples(range(0, 31)), window_s=30)
    v = yd.verdict(m)
    assert v["code"] == "stable"
    assert m.advancement >= 0.95
    assert m.stalls == 0


def test_starvation_verdict() -> None:
    times = list(range(0, 6)) + [5] * 10 + list(range(6, 20))
    events = [{"dt": 1.0, "delta": 100000}] * 20
    m = yd.compute_metrics(_samples(times, ahead=0.0), window_s=30,
                           byte_events=events)
    v = yd.verdict(m)
    assert v["code"] == "starvation"
    assert m.stalls >= 1
    assert m.stall_total_s >= yd.STALL_MIN_S


def test_startup_failure() -> None:
    m = yd.compute_metrics(_samples([0] * 40), window_s=40)
    v = yd.verdict(m)
    assert v["code"] == "startup_failure"


def test_inconclusive_short_window() -> None:
    m = yd.compute_metrics(_samples(range(0, 8)), window_s=7)
    v = yd.verdict(m)
    assert v["code"] == "inconclusive"


def test_buffer_zero_is_valid() -> None:
    m = yd.compute_metrics(_samples(range(0, 31), ahead=0.0), window_s=30)
    assert m.buffer_ahead_min_s == 0.0


def test_compare_pairs() -> None:
    left = {"verdict": {"code": "stable"}}
    right = {"verdict": {"code": "starvation"}}
    assert yd.compare(left, right)["code"] == "difference"
    assert yd.compare(left, left)["code"] == "both_stable"
    assert yd.compare(right, right)["code"] == "both_impaired"
    assert yd.compare(left, {})["code"] == "incomplete"


def test_pause_and_end_transitions_are_not_stalls() -> None:
    pause = [
        {"t": 10.0, "ts": 0.0, "paused": False},
        {"t": 10.0, "ts": 1.0, "paused": True},
        {"t": 10.0, "ts": 2.0, "paused": True},
        {"t": 11.0, "ts": 3.0, "paused": False},
    ]
    ended = [
        {"t": 10.0, "ts": 0.0},
        {"t": 10.0, "ts": 1.0, "ended": True},
        {"t": 10.0, "ts": 2.0, "ended": True},
    ]
    assert yd.compute_metrics(pause, window_s=30).stalls == 0
    assert yd.compute_metrics(ended, window_s=30).stalls == 0


def test_stall_duration_stops_at_last_frozen_sample() -> None:
    # t: 1,1,1,2; wall: 0,1,2,3 -> замерший интервал 2 c (до ts=2),
    # а не 3 c (до момента, когда медиа уже продвинулось).
    samples = [
        {"t": 1.0, "ts": 0.0}, {"t": 1.0, "ts": 1.0},
        {"t": 1.0, "ts": 2.0}, {"t": 2.0, "ts": 3.0},
    ]
    m = yd.compute_metrics(samples, window_s=30)
    assert m.stalls == 1
    assert m.stall_total_s == 2.0
    assert m.longest_stall_s == 2.0
