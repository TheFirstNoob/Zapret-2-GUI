"""User lists in non-UTF-8 encodings must not be rewritten/corrupted."""
from server import api_lists


def test_normalize_user_lists_skips_cp1251(tmp_path, monkeypatch):
    lists = tmp_path / "lists"
    lists.mkdir()
    path = lists / "list-include-user.txt"
    raw = "example.com\n# комментарий\n".encode("cp1251")
    path.write_bytes(raw)
    monkeypatch.setattr(api_lists, "get_root_dir", lambda: tmp_path)
    api_lists.normalize_user_lists()
    assert path.read_bytes() == raw


def test_normalize_user_lists_removes_bom_from_utf8(tmp_path, monkeypatch):
    lists = tmp_path / "lists"
    lists.mkdir()
    path = lists / "list-include-user.txt"
    path.write_bytes("\ufeffexample.com\n".encode("utf-8"))
    monkeypatch.setattr(api_lists, "get_root_dir", lambda: tmp_path)
    api_lists.normalize_user_lists()
    data = path.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf")
    assert data.replace(b"\r\n", b"\n") == b"example.com\n"


def test_get_list_decodes_cp1251_without_replacement(tmp_path, monkeypatch):
    lists = tmp_path / "lists"
    lists.mkdir()
    path = lists / "list-include-user.txt"
    path.write_bytes("example.com\n# комментарий\n".encode("cp1251"))
    monkeypatch.setattr(api_lists, "get_root_dir", lambda: tmp_path)
    out = api_lists.get_list(None, "list-include-user.txt")
    assert out["status"] == "ok"
    assert "комментарий" in out["content"]
    assert "\ufffd" not in out["content"]
