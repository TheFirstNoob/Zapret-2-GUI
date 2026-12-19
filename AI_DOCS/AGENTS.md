# AGENTS.md — Zapret 2 GUI: правила работы

> Обновлено 2026-12-16. **Текущее состояние — только в [`../STATE.md`](../STATE.md).** Этот файл — правила; при противоречии верить STATE.md, коду и git.
> Сейчас: опубликован **Pre-Release 0.13** (winws2 1.0.8); в ветке `exp/zapret2-1.0.9` готовится **0.14 Pre-Release** (winws2 1.0.9), она **не опубликована**. В `VERSION`, `core/config.py`, `version_info.txt`, `release.json` пока 0.13 — намеренно.

## 0. Границы состояния

- **Опубликованное:** GitHub Release `Pre-Release-0.13` → тег `435b491`, winws2 1.0.8 (657 920 B, `9118b6b6…bed6`), 8 pretty-ассетов. Релиз immutable; не менять 0.13-архивы, `release.json`, `release.json.sig`, тег.
- **Готовится:** ветка `exp/zapret2-1.0.9` (== origin), содержит `main` как предка + текущие 0.14-правки; winws2 1.0.9 (667 136 B, `9f03a077…ed2d`, lua_compat 6).
- **`main`** @ `d7b7854` — 56 пост-релизных коммитов сверх тега, тоже 0.13/1.0.8; в 0.13-ассеты они не входят. **Не merge 0.14 в main и не менять `main/VERSION` / `main/release.json` на 0.14** без готового релиза и решения владельца: клиенты могут получить раннее уведомление.
- `exp` уже содержит `main` как предка. Синхронизация сейчас не требуется; новые main-коммиты — только merge main→exp, не наоборот.
- Проверки на HEAD (2026-12-16): **589 passed** + **47 security**; compileall/args_golden/check_arg_file/js_bundle/status_contract/api_smoke — OK; CI на HEAD зелёный.

## 1. Железные правила

### Файлы и кодировки
- Текст — UTF-8 без BOM; `.bat/.cmd` — `chcp 65001` + UTF-8 без BOM + CRLF; `.ps1` — CRLF + BOM (PS 5.1). `.gitattributes` — LF для текста.
- Не править `presets/` в рамках UI/аудита без отдельного решения; не трогать `tools/ui/` (там идёт работа другого агента).
- `presets/auto.txt` статичен (меняется только вручную); `presets/custom.txt` генерируется тестером; не редактировать вручную.

### Пути и аргументы
- Основной запуск и служба — длинные пути через `@conf`; 8.3 — только аварийный bat-фолбэк. `--lua-init` — только `--lua-init=@path`; отдельный аргумент с путём ломает разбор winws2.
- Имя блоба — Lua identifier (не с цифры). C-side `--payload` по умолчанию `all`; Lua-функции без `:payload=` матчат только known-payload.
- `tcp_ts` — только на fake, не на multisplit (PAWS). `nodrop` не ставить на SNI-блоки.
- Позиции `pos` в CLI zero-based; одиночный `pos=1` валиден. `--wf-raw-filter` в 1.0.9 объединяется с базовым фильтром по AND; WS-сегмент свой raw-filter не добавляет.
- WS-режим: с 0.14 default `youtube_ws_fixer=true` — stock `wssize_fixer` (только при `engine==1.0.9`, как Flowseal main 25e5ea9); `false` = legacy `wssize-compensate` (opt-out). A/B-выигрыш не доказан; возвращать default без нового A/B нельзя.

### Служба и процессы
- `zapret2` — winws2.exe напрямую; binPath/чтение — Win32 API; `sc qc` для длинных путей не показатель. Перед stop/remove понять, чей процесс; winws2 гасить только по path/ownership.
- После игровых/UDP правок нужна переустановка службы; списки применяются к новым подключениям без рестарта. Служба из другой папки — mismatch (не трогать).
- Любые live-действия (stop/start службы, DNS, hosts, реестр, задачи, тесты сети) — только с явным разрешением владельца; после lab обязательно проверить Running и восстановить state.

### Данные и пользовательские файлы
- `hosts` — только атомарно; не заменять системный hosts целиком. `lists/ipset-exclude.txt` — системный, user — `ipset-exclude-user.txt`.
- **`games.json` — пользовательский файл. Обновление его не перезаписывает.** Новые встроенные игры из `core/games.py` добавляются в память при `load_games` (выключенными) и сохраняются при следующей записи; не заменять файл дефолтами. user-списки/конфиг/`custom.txt` также не перезаписывать.
- Секреты/ключи не коммитить. Чувствительные сетевые данные — только локально (gitignored), в репо — обезличенные выжимки. `logs/yt_quic_profile` — браузерный профиль с cookies, не «обычный лог», не коммитить/не архивировать.
- `version_info.txt`, `VERSION`, `core/config.py:VERSION` держать синхронными. При релизе 0.14: `release.json.artifacts[].file` = pretty-имя GitHub, `canonical_file` = имя из `Windows build`; sidecar `.sha256` — без повторного `.zip` (новая схема); 0.13-манифест не менять.

### Тесты и live
- **Не запускать `pytest` без пути / по всему дереву:** в `_analysis` есть live-скрипты с побочными эффектами. Использовать `python -m pytest tests` и `python -m pytest tools/security` (в корне есть pytest.ini, но scoped-команды — правило).
- `python tools/api_smoke.py` использует временный root; `args_golden.py compare`, `check_arg_file.py`, `js_bundle_check.py`, `status_contract.py` — безопасны. Не запускать `_analysis/*live*` и старые live-скрипты.
- Тесты не должны менять реальные hosts/DNS/службу/задачи; состояние после тестов не должно содержать изменённых tracked-файлов.
- Перед сдачей минимум: `compileall`, `pytest tests`, `pytest tools/security`, args golden, JS, api_smoke, status contract; для изменений в 1.0.9-слое — scoped-тесты `test_engine_compat`, `test_youtube_ws_segment`, `test_api_info_contract`.

### Документация и команда
- Актуальный статус — **`../STATE.md`**. `AI_DOCS/README.md` — индекс с пометками актуальности; документы с HISTORICAL не являются инструкцией к текущему состоянию.
- После релиза/изменения версии обновить STATE, README и CHANGELOG. Не размазывать состояние по нескольким «главным» докам.
- Старые `_analysis/team/ROSTER.md` и CONTEXT-PACK не являются живым реестром агентов; в новой сессии сначала `list_agents` и shared task board. Старых durable-агентов может не быть. Один домен — один владелец; write-scopes не пересекать.

## 2. Архитектура (кратко)

```
main.py (UAC, pywebview/WebView2, single-instance, --discord-fix-helper)
  → server/server.py (loopback HTTP, token) → server/api_*.py
  → core/launcher.py (presets → args → @conf, validate_args)
  → core/tester.py / tester_probes.py / full_analyzer.py
  → core/service_manager.py, zapret_controller.py, diagnostics.py, games.py
  → core/updater.py (Ed25519, manifests, portable runtime), core/discord_fix*.py
frontend/index.html + frontend/js/app/*.js → bundle (js_bundle_check)
```

- Пресеты — текстовые шаблоны: `@lua @blobs @lists`, `%GameFilter%`, тогглы — подставляет launcher. Запуск — через `@conf`.
- `youtube_ws_segment` / `youtube_ws_fixer` должны проходить через config → API → launcher → controller/service → tester; при правках проверять ВСЕ tester-перезапуски (A/B, CDN-верификация, probe_blobs, full_analysis, recheck).
- `core/engine_compat.py` — версия/SHA/Lua guard (не блокирует старт, кроме ws_fixer gate). Сверять с `winws2 --version`; 1.0.9 ожидает `lua_compat_ver 6`.
- Сборка: `build.py` (EXE), `build_portable.py`, `build_lite.py`; подпись — `tools/security/sign_release.py`; публикация — `tools/release_publish.py` (pretty-only GitHub; canonical в git/jsDelivr).
- `Windows build/` в git — канонические имена; GitHub Release — pretty-имена; jsDelivr — canonical из тега. Не путать (см. `STATE.md`).

## 3. Документация

- `../STATE.md` — статус, решения, открытые задачи; единственный вход.
- `README.md`, `CHANGELOG.md` — пользовательские; статус 0.14 — «в разработке», 0.13 — опубликован.
- `AI_DOCS/README.md` — индекс; актуальные: `AGENTS.md`, `PROJECT_MAP.md`, `STRATEGY_GUIDE.md`, `ENGINEERING_NOTES.md`, `IPSETS_V3NILLA.md`, `PLAN_WEBVIEW2_FALLBACK.md`, `ARG_FILE_RESEARCH_2026-10-14.md`, `YOUTUBE_VIDEO_STALL_2026-11.md` (исторический research).
- HISTORICAL: `RELEASE_CHECKLIST.md` (0.11), `rules.md` (0.11), `TEAM_PLAYBOOK.md`, `RELEASE_READINESS_0.11.md`, `RELEASE_READINESS_0.13.md`, `RELEASE_NOTES_0.13.md`, `RECHECK_2026-11-15.md`, `TECH_AUDIT_2026-11-14.md`, `UPSTREAM_SYNC_2026-11-14.md`. Их не использовать как текущие инструкции.
- Аудит 2026-12-16 — `_analysis/audit-2026-12-16/` (00-CONSOLIDATED, 00-INCIDENT, 01–08).
