"""Тестовые API пробников YouTube: QUIC-сессия."""
import time

from server import api_youtube_quic as quic_api


class _Ctx:
    pass


def test_quic_start_rejects_bad_url(monkeypatch) -> None:
    out = quic_api.youtube_quic_start(_Ctx(), {"url": "nope"})
    assert out["status"] == "error"


def test_quic_start_and_close(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(quic_api, "get_root_dir", lambda: tmp_path)
    monkeypatch.setattr(quic_api.youtube_probe, "discover_media_hosts",
                        lambda vid, **kw: ["rr1---sn-abc-x.googlevideo.com"])
    monkeypatch.setattr(quic_api.youtube_probe, "open_quic_session",
                        lambda vid, prof, **kw: {"pid": 1, "port": 1,
                                                 "url": "u", "hosts": kw.get("hosts", []),
                                                 "profile": str(prof)})
    monkeypatch.setattr(quic_api.youtube_probe, "sample_session",
                        lambda port, seconds=12.0: {"protocols": {"h3": 3},
                                                    "remote_ips": ["1.2.3.4"],
                                                    "media_bytes": 1000, "error": ""})
    monkeypatch.setattr(quic_api.youtube_probe, "close_quic_session", lambda prof: None)
    out = quic_api.youtube_quic_start(_Ctx(), {"url": "https://youtu.be/-Td4It4H_Uc"})
    assert out["status"] == "ok"
    for _ in range(50):
        st = quic_api.youtube_quic_status(_Ctx())
        if st["state"] in ("done", "error"):
            break
        time.sleep(0.05)
    st = quic_api.youtube_quic_status(_Ctx())
    assert st["state"] == "done"
    assert st["result"]["hosts"]
    assert st["result"]["media_check"]["protocols"]["h3"] == 3
    assert st["result"]["h3_share"] == 1.0
    assert quic_api.youtube_quic_close(_Ctx())["status"] == "ok"


def test_quic_manual_hosts_skip_discovery(monkeypatch, tmp_path) -> None:
    called = {"discover": 0, "hosts": None}

    def _discover(vid, **kw):
        called["discover"] += 1
        return ["rr9---sn-should-not-be-used.googlevideo.com"]

    monkeypatch.setattr(quic_api, "get_root_dir", lambda: tmp_path)
    monkeypatch.setattr(quic_api.youtube_probe, "discover_media_hosts", _discover)

    def _open(vid, prof, **kw):
        called["hosts"] = list(kw.get("hosts") or [])
        return {"pid": 1, "port": 1, "url": "u", "hosts": called["hosts"],
                "profile": str(prof)}

    monkeypatch.setattr(quic_api.youtube_probe, "open_quic_session", _open)
    monkeypatch.setattr(quic_api.youtube_probe, "sample_session",
                        lambda port, seconds=12.0: {"protocols": {"h3": 1},
                                                    "remote_ips": ["1.2.3.4"],
                                                    "media_bytes": 10, "error": ""})
    monkeypatch.setattr(quic_api.youtube_probe, "close_quic_session", lambda prof: None)
    out = quic_api.youtube_quic_start(
        _Ctx(), {"url": "https://youtu.be/-Td4It4H_Uc",
                 "hosts": "https://RR1---sn-abc.googlevideo.com:443/videoplayback?x=1"})
    assert out["status"] == "ok"
    for _ in range(50):
        st = quic_api.youtube_quic_status(_Ctx())
        if st["state"] in ("done", "error"):
            break
        time.sleep(0.05)
    st = quic_api.youtube_quic_status(_Ctx())
    assert st["state"] == "done", st
    assert called["discover"] == 0
    assert called["hosts"] == ["rr1---sn-abc.googlevideo.com"]


def test_quic_manual_hosts_invalid(monkeypatch) -> None:
    out = quic_api.youtube_quic_start(
        _Ctx(), {"url": "https://youtu.be/-Td4It4H_Uc", "hosts": "example.com"})
    assert out["status"] == "error"
    assert "googlevideo" in out["message"]


def test_manual_hosts_normalization() -> None:
    assert quic_api._manual_hosts({"host": "rr2---sn-x.googlevideo.com"}) == [
        "rr2---sn-x.googlevideo.com"]
    assert quic_api._manual_hosts({"hosts": ["https://rr3---sn-y.googlevideo.com:443/"]}) == [
        "rr3---sn-y.googlevideo.com"]
    assert quic_api._manual_hosts({"hosts": "a.example.com, rr4---sn-z.googlevideo.com"}) == [
        "rr4---sn-z.googlevideo.com"]
    assert quic_api._manual_hosts({}) == []


def test_quic_plain_mode_without_force(monkeypatch, tmp_path) -> None:
    seen = {"hosts": None}
    monkeypatch.setattr(quic_api, "get_root_dir", lambda: tmp_path)

    def _open(vid, prof, **kw):
        seen["hosts"] = list(kw.get("hosts") or [])
        return {"pid": 1, "port": 1, "url": "u", "hosts": seen["hosts"],
                "profile": str(prof)}

    monkeypatch.setattr(quic_api.youtube_probe, "open_quic_session", _open)
    monkeypatch.setattr(quic_api.youtube_probe, "sample_session",
                        lambda port, seconds=12.0: {"protocols": {"http/2": 4},
                                                    "remote_ips": ["1.2.3.4"],
                                                    "media_bytes": 100, "error": ""})
    monkeypatch.setattr(quic_api.youtube_probe, "close_quic_session", lambda prof: None)
    out = quic_api.youtube_quic_start(_Ctx(), {"url": "https://youtu.be/-Td4It4H_Uc",
                                               "force": False})
    assert out["status"] == "ok"
    for _ in range(50):
        st = quic_api.youtube_quic_status(_Ctx())
        if st["state"] in ("done", "error"):
            break
        time.sleep(0.05)
    st = quic_api.youtube_quic_status(_Ctx())
    assert st["state"] == "done", st
    assert seen["hosts"] == []
    assert st["result"]["mode"] == "plain"
    assert st["result"]["force_quic"] is False
    assert st["result"]["h3_share"] == 0.0

def test_quic_h3_share_requires_media_bytes(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(quic_api, "get_root_dir", lambda: tmp_path)
    monkeypatch.setattr(quic_api.youtube_probe, "open_quic_session",
                        lambda vid, prof, **kw: {"pid": 1, "port": 1,
                                                 "url": "u", "hosts": [],
                                                 "profile": str(prof)})
    monkeypatch.setattr(quic_api.youtube_probe, "sample_session",
                        lambda port, seconds=12.0: {"protocols": {"h3": 2},
                                                    "remote_ips": ["1.2.3.4"],
                                                    "media_bytes": 0, "error": ""})
    monkeypatch.setattr(quic_api.youtube_probe, "close_quic_session", lambda prof: None)
    out = quic_api.youtube_quic_start(_Ctx(), {"url": "https://youtu.be/-Td4It4H_Uc"})
    assert out["status"] == "ok"
    for _ in range(50):
        st = quic_api.youtube_quic_status(_Ctx())
        if st["state"] in ("done", "error"):
            break
        time.sleep(0.05)
    st = quic_api.youtube_quic_status(_Ctx())
    assert st["state"] == "done", st
    assert st["result"]["h3_share"] is None
