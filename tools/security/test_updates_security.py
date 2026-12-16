"""Тесты безопасности обновлений: подпись Ed25519 (RFC 8032), манифест релиза.

Запуск: python tools/security/test_updates_security.py
"""
import json
import sys
import tempfile
import unittest
import unittest.mock as mock
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core import update_verify as uv  # noqa: E402
from core import updater as up  # noqa: E402
from core import updates as ups  # noqa: E402
from core.config import VERSION  # noqa: E402
from server import api_update  # noqa: E402
from server import server as srv  # noqa: E402
from server.app_state import STATE  # noqa: E402

# RFC 8032, раздел 7.1 — эталонные векторы Ed25519.
V1_SK = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
V1_PK = "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
V1_SIG = ("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
          "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
V2_SK = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"
V2_PK = "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c"
V2_MSG = bytes.fromhex("72")
V2_SIG = ("92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
          "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")


class TestRfc8032Vectors(unittest.TestCase):
    """Реализация обязана совпадать с эталонными векторами RFC."""

    def test_vector1_public_key(self):
        self.assertEqual(uv.public_key_from_secret(V1_SK), V1_PK)

    def test_vector1_signature(self):
        self.assertEqual(uv.sign(b"", V1_SK), V1_SIG)

    def test_vector1_verify(self):
        self.assertTrue(uv.verify(b"", V1_SIG, V1_PK))

    def test_vector2_one_byte_message(self):
        self.assertEqual(uv.public_key_from_secret(V2_SK), V2_PK)
        self.assertEqual(uv.sign(V2_MSG, V2_SK), V2_SIG)
        self.assertTrue(uv.verify(V2_MSG, V2_SIG, V2_PK))


class TestVerifyGuards(unittest.TestCase):
    def test_tampered_message_rejected(self):
        self.assertFalse(uv.verify(b"x", V1_SIG, V1_PK))

    def test_wrong_key_rejected(self):
        self.assertFalse(uv.verify(b"", V1_SIG, V2_PK))

    def test_truncated_signature_rejected(self):
        self.assertFalse(uv.verify(b"", V1_SIG[:40], V1_PK))

    def test_garbage_rejected_without_exception(self):
        self.assertFalse(uv.verify(b"", "not-a-signature", V1_PK))
        self.assertFalse(uv.verify(b"", V1_SIG, "not-a-key"))

    def test_empty_key_fails_closed(self):
        # Пустой ключ (канал не настроен) не должен ничего «пропускать».
        self.assertFalse(uv.verify(b"", V1_SIG, None))
        self.assertFalse(uv.verify(b"", V1_SIG, ""))

    def test_embedded_key_is_not_a_test_vector(self):
        # Трипваер: вшитый боевой ключ не должен оказаться ключом из RFC или
        # тестов — они публичны, подпись ими сможет сделать кто угодно.
        self.assertNotIn(uv.PUBKEY, (V1_PK, V2_PK))
        if uv.PUBKEY:
            self.assertEqual(len(uv._decode_hex_or_b64(uv.PUBKEY, 32)), 32)
            self.assertTrue(uv.pubkey_fingerprint())

    def test_base64_signature_roundtrip(self):
        import base64
        sig_b64 = base64.b64encode(bytes.fromhex(V1_SIG)).decode("ascii")
        self.assertTrue(uv.verify(b"", sig_b64, V1_PK))

    def test_keygen_roundtrip(self):
        sk, pk = uv.keygen()
        sig = uv.sign(b"manifest-bytes", sk)
        self.assertTrue(uv.verify(b"manifest-bytes", sig, pk))
        self.assertFalse(uv.verify(b"manifest-byte5", sig, pk))

    def test_fingerprint_stable_and_distinct(self):
        fp1 = uv.pubkey_fingerprint(V1_PK)
        self.assertEqual(fp1, uv.pubkey_fingerprint(V1_PK))
        self.assertEqual(len(fp1), 12)
        self.assertNotEqual(fp1, uv.pubkey_fingerprint(V2_PK))
        self.assertEqual(uv.pubkey_fingerprint(""), "")


def _manifest(**overrides):
    base = {
        "schema": 1,
        "version": "0.9",
        "tag": "Pre-Release-0.9",
        "artifacts": {
            "exe": {"file": "Zapret2GUI.zip", "sha256": "a" * 64,
                    "exe_sha256": "d" * 64},
            "portable": {"file": "Zapret2GUI-portable.zip",
                         "sha256": "b" * 64},
            "lite": {"file": "Zapret2GUI-lite.zip", "sha256": "c" * 64},
        },
    }
    for key, value in overrides.items():
        if key == "artifacts":
            base["artifacts"] = value
        else:
            base[key] = value
    return base


class TestReleaseManifest(unittest.TestCase):
    """Манифест релиза: тег, анти-даунгрейд, артефакты, корректность sha."""

    def test_valid_manifest_accepted(self):
        self.assertIsNone(up.validate_release(
            _manifest(), "Pre-Release-0.9", "0.8", "exe"))

    def test_tag_mismatch_rejected(self):
        err = up.validate_release(_manifest(), "Pre-Release-0.8", "0.8", "exe")
        self.assertIn("релиз", err or "")

    def test_downgrade_rejected(self):
        err = up.validate_release(_manifest(version="0.8"),
                                  "Pre-Release-0.9", "0.9", "exe")
        self.assertIn("новее", err or "")

    def test_same_version_rejected(self):
        err = up.validate_release(_manifest(version="0.9"),
                                  "Pre-Release-0.9", "0.9", "exe")
        self.assertIn("новее", err or "")

    def test_missing_artifact_rejected(self):
        m = _manifest(artifacts={"exe": {"file": "x.zip", "sha256": "a" * 64}})
        err = up.validate_release(m, "Pre-Release-0.9", "0.8", "portable")
        self.assertIn("артефакт", err or "")

    def test_bad_sha_rejected(self):
        m = _manifest(artifacts={"exe": {"file": "x.zip", "sha256": "zz"}})
        err = up.validate_release(m, "Pre-Release-0.9", "0.8", "exe")
        self.assertIn("сумма", err or "")

    def test_non_dict_rejected(self):
        self.assertIsNotNone(up.validate_release([], "Pre-Release-0.9",
                                                 "0.8", "exe"))

    def test_fetch_update_refuses_without_hash(self):
        # Без подтверждённой контрольной суммы сеть не трогаем вообще.
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(RuntimeError):
                up.fetch_update("exe", "Pre-Release-0.9", Path(td),
                                sha256_expected=None)

    def test_wrong_schema_rejected(self):
        err = up.validate_release(_manifest(schema=99), "Pre-Release-0.9",
                                  "0.8", "exe")
        self.assertIn("формат", err or "")

    def test_missing_schema_rejected(self):
        m = _manifest()
        del m["schema"]
        self.assertIsNotNone(up.validate_release(m, "Pre-Release-0.9",
                                                 "0.8", "exe"))

    def test_exe_without_inner_hash_rejected(self):
        m = _manifest(artifacts={
            "exe": {"file": "Zapret2GUI.zip", "sha256": "a" * 64}})
        err = up.validate_release(m, "Pre-Release-0.9", "0.8", "exe")
        self.assertIn("exe", (err or "").lower())


class TestAssetNames(unittest.TestCase):
    """0.10+: pretty-имена ассетов; каноническое - запасной путь. Зеркало
    jsDelivr всегда каноническое (в git файлы не переименовываются)."""

    def test_download_url_pretty_first(self):
        primary, mirror = up.download_url("exe", "Pre-Release-0.10")
        self.assertTrue(primary[0].endswith("Zapret2GUI-Full-PyInstaller.zip"))
        self.assertTrue(primary[1].endswith("Zapret2GUI.zip"))
        self.assertIn("Windows%20build/Zapret2GUI.zip", mirror)
        self.assertNotIn("Full-PyInstaller", mirror)

    def test_fetch_update_tries_pretty_then_canonical(self):
        calls = []
        payload = b"zip-bytes"

        def fake_download(url, dest, timeout=300):
            calls.append(url)
            if "Full-PyInstaller" in url:
                raise RuntimeError("HTTP 404")
            dest.write_bytes(payload)

        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(up, "_download", side_effect=fake_download):
            p = up.fetch_update("exe", "Pre-Release-0.10", Path(td),
                                sha256_expected=_sha256(payload))
            self.assertTrue(p.is_file())
        self.assertEqual(len(calls), 2)
        self.assertIn("Full-PyInstaller", calls[0])
        self.assertIn("releases/download", calls[1])
        self.assertTrue(calls[1].endswith("Zapret2GUI.zip"))

    def test_fetch_update_falls_back_to_mirror_on_bad_hash(self):
        calls = []
        good = b"good-zip"

        def fake_download(url, dest, timeout=300):
            calls.append(url)
            dest.write_bytes(b"corrupt" if "github.com" in url else good)

        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(up, "_download", side_effect=fake_download):
            p = up.fetch_update("portable", "Pre-Release-0.10", Path(td),
                                sha256_expected=_sha256(good))
            self.assertTrue(p.is_file())
        self.assertEqual(len(calls), 3)  # pretty, canonical, зеркало
        self.assertIn("jsdelivr", calls[-1])


def _sha256(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


def _portable_zip(path: Path, file_data=b"print(1)", tamper=False,
                  traversal=False, manifest=True):
    """Собрать мини-portable архив: app/core/x.py + update_manifest.json."""
    names = {"core/x.py": file_data}
    if manifest:
        names["update_manifest.json"] = json.dumps(
            {"version": "9.9", "files": {"core/x.py": _sha256(b"print(1)")}}
        ).encode()
    if tamper:
        # Меняем данные ДО записи: manifest выше остаётся с исходным sha256,
        # а zipfile не получает дубликат имени (и warning).
        names["core/x.py"] = b"evil()"
    with zipfile.ZipFile(path, "w") as zf:
        for rel, data in names.items():
            zf.writestr("app/" + rel, data)
        if traversal:
            zf.writestr("app/../evil.txt", b"evil")
    return path


class TestPortableApply(unittest.TestCase):
    """Распаковка: проверка файлов по манифесту ДО записи в установку."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        (self.root / "core").mkdir()

    def tearDown(self):
        self.td.cleanup()

    def test_verified_files_applied(self):
        zp = _portable_zip(self.root / "upd.zip")
        up.apply_portable(zp, self.root, progress_cb=None)
        self.assertTrue((self.root / "core" / "x.py").is_file())

    def test_corrupt_file_rejected_without_changes(self):
        zp = _portable_zip(self.root / "upd.zip", tamper=True)
        with self.assertRaises(RuntimeError):
            up.apply_portable(zp, self.root)
        self.assertFalse((self.root / "core" / "x.py").exists())

    def test_path_traversal_rejected(self):
        zp = _portable_zip(self.root / "upd.zip", traversal=True)
        with self.assertRaises(RuntimeError):
            up.apply_portable(zp, self.root)
        self.assertFalse((self.root.parent / "evil.txt").exists())
        self.assertFalse((self.root / "evil.txt").exists())

    def test_missing_manifest_rejected(self):
        zp = _portable_zip(self.root / "upd.zip", manifest=False)
        with self.assertRaises(RuntimeError):
            up.apply_portable(zp, self.root)
        self.assertFalse((self.root / "core" / "x.py").exists())


class TestExePrepare(unittest.TestCase):
    """EXE-обновление: внутренний exe сверяется по подписанному манифесту."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def _exe_zip(self):
        zp = self.root / "upd.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("Zapret2GUI.exe", b"MZ-fake-exe")
        return zp

    def test_exe_hash_ok(self):
        zp = self._exe_zip()
        up.prepare_exe_update(zp, self.root,
                              exe_sha256=_sha256(b"MZ-fake-exe"))
        self.assertTrue((self.root / "Zapret2GUI.exe.new").is_file())
        self.assertTrue((self.root / "_update_self.bat").is_file())

    def test_exe_hash_mismatch_rejected(self):
        zp = self._exe_zip()
        with self.assertRaises(RuntimeError):
            up.prepare_exe_update(zp, self.root, exe_sha256="0" * 64)
        self.assertFalse((self.root / "_update_self.bat").exists())

    def test_exe_hash_missing_fails_closed(self):
        zp = self._exe_zip()
        with self.assertRaises(RuntimeError):
            up.prepare_exe_update(zp, self.root, exe_sha256=None)


class TestCrossImplementation(unittest.TestCase):
    """Сверка нашей Ed25519 с проверенной библиотекой (dev-окружение)."""

    def test_matches_cryptography(self):
        try:
            from cryptography.hazmat.primitives.asymmetric.ed25519 import (
                Ed25519PrivateKey, Ed25519PublicKey)
        except Exception:
            self.skipTest("cryptography не установлена")
        sk_hex, pk_hex = uv.keygen()
        msg = b"cross-check-message"
        ours = bytes.fromhex(uv.sign(msg, sk_hex))
        priv = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(sk_hex))
        self.assertEqual(priv.public_key().public_bytes_raw().hex(), pk_hex)
        # их подпись — нашей проверкой, нашу подпись — их проверкой
        self.assertTrue(uv.verify(msg, priv.sign(msg).hex(), pk_hex))
        Ed25519PublicKey.from_public_bytes(
            bytes.fromhex(pk_hex)).verify(ours, msg)


class TestVersionSources(unittest.TestCase):
    """Сведение независимых источников версии (raw/зеркало jsDelivr)."""

    def test_agree(self):
        self.assertEqual(ups.merge_version_sources("Pre-Release 0.9",
                                                   "Pre-Release 0.9"),
                         ("Pre-Release 0.9", None))

    def test_disagree_takes_newer(self):
        # Кэши CDN отстают друг от друга - это норма, берём более новую;
        # установка всё равно защищена подписью (update_verify).
        self.assertEqual(ups.merge_version_sources("Pre-Release 0.9",
                                                   "Pre-Release 0.8"),
                         ("Pre-Release 0.9", None))
        self.assertEqual(ups.merge_version_sources("Pre-Release 0.8",
                                                   "Pre-Release 0.9"),
                         ("Pre-Release 0.9", None))

    def test_single_source_ok(self):
        self.assertEqual(ups.merge_version_sources("Pre-Release 0.9", None),
                         ("Pre-Release 0.9", None))
        self.assertEqual(ups.merge_version_sources(None, "Pre-Release 0.9"),
                         ("Pre-Release 0.9", None))

    def test_both_missing(self):
        latest, err = ups.merge_version_sources(None, None)
        self.assertIsNone(latest)
        self.assertIsNotNone(err)


def _make_dist_zip(path: Path) -> None:
    # Мини-дистрибутив с корректным манифестом файлов (для worker-тестов).
    import hashlib
    data = b"ok"
    manifest = json.dumps({"version": "9.9", "files": {
        "core/marker.txt": hashlib.sha256(data).hexdigest()}}).encode()
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("core/marker.txt", data)
        zf.writestr("update_manifest.json", manifest)


class TestSettingsPackage(unittest.TestCase):
    """Экспорт/импорт настроек: метка версии (совместимость между версиями);
    импорт метку игнорирует, но отдаёт её GUI."""

    def test_export_meta_and_import(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "lists").mkdir()
            (root / "zapret2_config.json").write_text("{}", encoding="utf-8")
            (root / "lists" / "list-include-user.txt").write_text(
                "example.com\n", encoding="utf-8")
            p = up.export_settings_zip(root)
            self.assertIsNotNone(p)
            with zipfile.ZipFile(p) as zf:
                self.assertIn("settings_meta.json", zf.namelist())
                meta = json.loads(zf.read("settings_meta.json"))
                self.assertEqual(meta.get("version"), VERSION)
                self.assertEqual(meta.get("app"), "Zapret2GUI")
            self.assertEqual(up.read_settings_meta(p.read_bytes()).get(
                "version"), VERSION)
            imported, _ = up.import_settings_zip(p.read_bytes(), root)
            self.assertGreaterEqual(imported, 2)  # конфиг + user-список
            self.assertEqual(up.read_settings_meta(b"not-a-zip"), {})


class TestAppRestartBat(unittest.TestCase):
    """Portable-перезапуск: батник убивает процесс по PID и стартует заново."""

    def test_restart_bat_content(self):
        with tempfile.TemporaryDirectory() as td:
            bat = up.prepare_app_restart_bat(Path(td), 4242)
            self.assertTrue(bat.is_file())
            text = bat.read_text(encoding="ascii")
            self.assertIn("taskkill /F /PID 4242", text)
            self.assertIn('start ""', text)
            self.assertNotIn("\r\r\n", text)  # правило .bat в AGENTS


class TestUpdateWorkerSignature(unittest.TestCase):
    """Worker обязан ставить только обновления с валидной подписью."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        srv.init(self.root)
        self.sk, self.pk = uv.keygen()
        major, minor = ups.version_key(VERSION)[:2]
        self.new_version = f"{major}.{minor + 1}"
        self.tag = ups.tag_from_version(self.new_version)

    def tearDown(self):
        self.td.cleanup()

    def _signed(self, version=None):
        m = _manifest(version=version or self.new_version, tag=self.tag)
        raw = json.dumps(m).encode()
        return raw, uv.sign(raw, self.sk)

    def _run(self, manifest_bytes, sig, pubkey=""):
        zip_path = self.root / "update_portable.zip"
        _make_dist_zip(zip_path)
        with mock.patch.object(uv, "PUBKEY", pubkey), \
                mock.patch.object(up, "fetch_release_manifest",
                                  return_value=(manifest_bytes, sig)), \
                mock.patch.object(up, "fetch_update",
                                  return_value=zip_path), \
                mock.patch("core.service_manager.status",
                           return_value="not_installed"), \
                mock.patch("core.service_manager.is_installed",
                           return_value=False), \
                mock.patch("core.update_restore.windivert_emergency_unload",
                           return_value=[]):
            api_update.run_update_worker("portable", self.tag,
                                         {"tag": self.tag,
                                          "latest": self.new_version})
        return dict(STATE.updater_state)

    def test_signed_update_applied(self):
        raw, sig = self._signed()
        state = self._run(raw, sig, self.pk)
        self.assertIsNone(state["error"])
        self.assertTrue((state.get("result") or {}).get("signature_verified"))

    def test_tampered_manifest_rejected(self):
        raw, sig = self._signed()
        bad = raw.replace(b'"version": "' + self.new_version.encode() + b'"',
                          b'"version": "99.99"')
        state = self._run(bad, sig, self.pk)
        self.assertIn("подлинност", state["error"] or "")

    def test_unset_pubkey_rejected(self):
        raw, sig = self._signed()
        state = self._run(raw, sig, "")
        self.assertIn("подлинност", state["error"] or "")

    def test_downgrade_rejected(self):
        raw, sig = self._signed(version=VERSION)
        state = self._run(raw, sig, self.pk)
        self.assertIn("новее", state["error"] or "")

    def test_state_reset_between_runs(self):
        # После неудачного прогона следующий (успешный) не должен оставлять
        # чужой error/result в состоянии апдейтера.
        raw, sig = self._signed(version=VERSION)
        self._run(raw, sig, self.pk)
        raw, sig = self._signed()
        state = self._run(raw, sig, self.pk)
        self.assertIsNone(state["error"])
        self.assertTrue((state.get("result") or {}).get("signature_verified"))


class TestUpdateChannelConfigured(unittest.TestCase):
    def test_pubkey_configured(self):
        """Канал обновлений не должен существовать с пустым PUBKEY (аудит 2026-11-14)."""
        self.assertTrue(uv.PUBKEY, "PUBKEY пуст: обновления не установятся ни у кого")
        self.assertEqual(len(bytes.fromhex(uv.PUBKEY)), 32)
        self.assertEqual(uv.pubkey_fingerprint(), "50DCECF29451")


if __name__ == "__main__":
    unittest.main(verbosity=2)
