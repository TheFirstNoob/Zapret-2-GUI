# Release readiness 0.14

> **HISTORICAL — опубликованный 0.14 (winws2 1.0.9).** Не руководство для следующих релизов; актуальное состояние — `../STATE.md`.
>
> Статус: **опубликован 2027-01-01** (23:30 MSK). Тег `Pre-Release-0.14` → коммит `d065ae7`; 8 pretty-ассетов; подпись `50DCECF29451`:
> https://github.com/TheFirstNoob/Zapret-2-GUI/releases/tag/Pre-Release-0.14
>
> Это практический отчёт о подготовке, сборке и проверках 0.14 (не чек-лист «на будущее»).

## 1. Идентичность версии

- Версия: **0.14**; тег **Pre-Release-0.14**; дата релиза **2027-01-01**.
- Должны совпадать (и совпадают): `VERSION`, `core/config.py` (VERSION), `version_info.txt` (FileVersion `0.14.0.0`, ProductVersion `Pre-Release 0.14`), README/CHANGELOG.
- Движок: `bin/winws2.exe` = zapret2 **1.0.9** (667 136 B, SHA-256 `9f03a077…ed2d`, `lua_compat_ver 6`); 6 stock Lua = official 1.0.9; `EXPECTED_ENGINE=1.0.9`, `EXPECTED_LUA_COMPAT=6`.
- `release.json`: version `0.14`, tag `Pre-Release-0.14`, generated `2027-01-01T20:26:39Z`; `file` = pretty-имя GitHub, `canonical_file` = имя из `Windows build`; sidecar `.sha256` — без второго `.zip`.

## 2. Сборка (2027-01-01)

`python build.py`; `python build_portable.py`; `python build_lite.py` — все RC=0 (повторная сборка после аудиторских правок).

| Сборка | Канонический файл | Pretty-имя GitHub | Размер, B | SHA-256 |
|---|---|---|---|---|
| Full EXE | `Windows build/Zapret2GUI.zip` | `Zapret2GUI-Full-PyInstaller.zip` | 22 220 463 | `d97f101f…d00316` |
| Portable | `Windows build/Zapret2GUI-portable.zip` | `Zapret2GUI-portable-Recommended.zip` | 18 737 142 | `9efdef82…4e04b8a` |
| Lite | `Windows build/Zapret2GUI-lite.zip` | `Zapret2GUI-lite-CMD.zip` | 1 843 564 | `6e75eef2…3404026` |

- EXE: FileVersion `0.14.0.0`, ProductVersion `Pre-Release 0.14`; `Zapret2GUI.exe` SHA-256 `529283df…b653e1c0`.
- Portable: python 3.13.14, runtime rev `070a007233a8483c`; `app/update_manifest.json` version `Pre-Release 0.14`, 172 файла, runtime.rev на месте; `lua/stall_watch.lua` в архиве есть.
- Lite: `VERSION` = `Pre-Release 0.14`; WS-батники (`start-default-youtube-ws`, `start-default-alt-youtube-ws`, `service-install-youtube-ws`) используют stock `wssize_fixer` и не подключают `wssize-compensate.lua`; dry-run 11 пресетов OK.
- 0.13-архивы и тег не тронуты; копия 0.13-манифеста сохранена локально (вне репозитория).

## 3. Гейты (2027-01-01, релизный HEAD)

- `python -m compileall -q core server tools main.py build.py build_portable.py build_lite.py` — OK.
- `python -m pytest -q tests` → **615 passed**; `python -m pytest -q tools/security` → **47 passed**.
- `api_smoke` — OK; `args_golden compare` — OK; `check_arg_file` 11/11 + `--quoting` 5/5 — OK; `js_bundle_check` — OK; `status_contract` — OK; `git diff --check` — OK.
- CI на `eadebc8` (до релизного коммита) — success; CI релизного коммита `d065ae7` — **success**.

## 4. Контрольный аудит 0.14

Независимый аудитор + свой проход по `git diff Pre-Release-0.13..main` (90 коммитов). Найдено и исправлено до сборки:

- **Lite WS:** `start-*-youtube-ws.bat`/`service-install-youtube-ws.bat` собирались с `youtube_ws_fixer=False` (legacy `wssize_compensate`) вопреки GUI-дефолту. Теперь `build_lite._youtube_ws_args()` передаёт `youtube_ws_segment=True, youtube_ws_fixer=True`; тест `tests/test_lite_ws_variants.py`; проверено в собранном lite.
- **UI:** `toggleYoutubeWs` и `toggleYoutubeWsFixer` не входили в автосохранение — добавлены в общий change-обработчик.
- **Engine guard:** `stall_watch.lua` добавлен в `REQUIRED_LUA` (+тест на отсутствие).
- **Имена Lua:** статическая проверка `--lua-desync` отвергала динамически регистрируемые функции; теперь fail-open, если в пользовательском lua-init есть `_G[...]`/`load`/`rawset`/`setfenv`; для обычных файлов неизвестное имя по-прежнему отвергается (+тест).
- **Охват stall-watch:** уточнён в `core/youtube_watch_ranges.py`, UI, README, CHANGELOG: 74 префикса из goog.json + 4 локально наблюдаемых GGC-префикса (ISP-hosted, могут быть шире Google); в лог попадают только YouTube-домены.
- **Changelog:** исправлены `.disabled` (такого нет; pytest просто исключает `_analysis`), дата hosts (2026-12-21), счётчики тестов (615), «74 Google + 4 GGC»; добавлены пропущенные изменения после 0.13; заголовок/дата/структура 0.14.
- **Тесты после бампа версии:** `tests/test_updater_runtime.py` использовал 0.14 как «будущую» версию — фикстуры переведены на 0.15.

Проверено и чисто: `core/path_checks.py` (без побочных эффектов, семантика сохранена); `core/update_restore.py` + `server/api_update.py` + `core/updater.py` (stop/restore/update — блокеров не найдено); release-инфраструктура; отладочных остатков, временных путей и секретов в добавленном коде нет.

**Осознанный дизайн, не блокер:** `stall_watch` пишет host/IP (это объявлено в UI/README/CHANGELOG; переключатель opt-in, лог локальный, автоматически не отправляется). Он нужен для определения проблемных CDN-узлов. Если владелец захочет обезличенный режим — отдельное решение и отдельный формат лога.

## 5. Подпись

- Офлайн-ключ — вне репозитория (в профиле владельца); отпечаток `50DCECF29451` совпал с PUBKEY в `core/update_verify.py`.
- `python tools/security/sign_release.py --version 0.14 --tag Pre-Release-0.14 --key <offline-key>` → `release.json` + `release.json.sig`; инструмент проверил версию/тег, все три архива, движок в portable/lite, самопроверку подписи.
- Старый путь `C:\offline\…` из `RELEASE_READINESS_0.13.md` на машине не существует — ключ лежит в профиле владельца (путь в репозиторий не записывать).

## 6. Публикация и пост-проверки

1. Коммит 0.14 в `main` (код, доки, `Windows build/*`, `release.json`, `.sig`), затем `git push origin main`.
2. `python tools/release_publish.py --version 0.14 --tag Pre-Release-0.14 --notes AI_DOCS/RELEASE_NOTES_0.14.md --dry-run` → 8 ассетов, RC=0.
3. Публикация (при желании сначала `--keep-draft`, проверить draft, затем publish). Релиз immutable.
4. После публикации (проверено 01.01.2027): 8 pretty-ассетов; тег указывает на `d065ae7`; SHA-256/digest'ы всех ассетов совпали с `release.json`; подпись манифеста валидна (скачан и проверен); SHA256 в описании релиза; jsDelivr отдаёт `release.json` 0.14; CI `d065ae7` — success; STATE обновлён.
5. Live-копию на рабочем столе синхронизировать отдельно — точечно, с бэкапом, по решению владельца. На момент релиза она 0.13, `service_run.conf` исходный (4328 B, SHA `9A6E3647…`), `zapret2` Running; live не трогали.

## 7. Грабли

- Не пересобирать после `sign_release.py`: хеши в `release.json` разойдутся.
- Полный EXE-архив >20 MB jsDelivr не отдаёт; GitHub — основной источник, portable/lite — зеркало.
- EXE-обновление 0.13→0.14 — вручную (старый updater внутри 0.13 не содержит исправлений); self-update-исправления рассчитаны на 0.14+.
- Не включать в коммит чужой untracked `tools/ui/`.
- Пользовательские файлы (`games.json`, `lists/*-user*.txt`, `zapret2_config.json`, `presets/custom.txt`) не перезаписываются.
