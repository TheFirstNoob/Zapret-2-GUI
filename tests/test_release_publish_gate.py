"""Release publish must fail closed when canonical .sha256 sidecars are stale."""
import hashlib
import json

from core import update_verify
from tools import release_publish as rp


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _repo(tmp_path, monkeypatch, *, stale_sidecar: bool = False):
    build = tmp_path / "Windows build"
    build.mkdir()
    arts = {}
    for kind, canon in {
        "exe": "Zapret2GUI.zip",
        "portable": "Zapret2GUI-portable.zip",
        "lite": "Zapret2GUI-lite.zip",
    }.items():
        data = (kind + "-payload").encode()
        path = build / canon
        path.write_bytes(data)
        digest = _sha(data)
        side = digest if not (stale_sidecar and kind == "portable") else "0" * 64
        (build / (canon + ".sha256")).write_text(
            f"{side}  {canon}\n", encoding="ascii")
        arts[kind] = {"file": rp.ASSETS[kind][1], "canonical_file": canon,
                      "size": len(data), "sha256": digest}
    (tmp_path / "VERSION").write_text("Pre-Release 0.13\n", encoding="utf-8")
    (tmp_path / "release.json").write_text(json.dumps({
        "version": "0.13", "tag": "Pre-Release-0.13", "artifacts": arts,
    }), encoding="utf-8")
    (tmp_path / "release.json.sig").write_text("sig", encoding="ascii")
    monkeypatch.setattr(rp, "REPO", tmp_path)
    monkeypatch.setattr(rp, "_portable_runtime_problems", lambda _p: [])
    monkeypatch.setattr(update_verify, "verify", lambda *_a, **_k: True)


def test_release_gate_accepts_matching_sidecars(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch)
    assert rp._verify_release_inputs("0.13", "Pre-Release-0.13") == []


def test_release_gate_rejects_stale_sidecar(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, stale_sidecar=True)
    errors = rp._verify_release_inputs("0.13", "Pre-Release-0.13")
    assert errors
    assert any("sha256" in e.lower() or "sidecar" in e.lower()
               for e in errors)


def test_release_gate_rejects_canonical_in_file(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch)
    mf = tmp_path / "release.json"
    doc = json.loads(mf.read_text(encoding="utf-8"))
    doc["artifacts"]["exe"]["file"] = "Zapret2GUI.zip"
    doc["artifacts"]["exe"].pop("canonical_file", None)
    mf.write_text(json.dumps(doc), encoding="utf-8")
    errors = rp._verify_release_inputs("0.13", "Pre-Release-0.13")
    assert any("GitHub asset" in e for e in errors)
    assert any("canonical_file" in e for e in errors)
