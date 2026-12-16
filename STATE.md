# STATE — Zapret 2 GUI

> Обновлено: 2026-12-16. Это единственный вход в текущее состояние проекта. Документы в `AI_DOCS/` — правила/история; если они противоречат этому файлу или git — истина здесь и в коде.

## Состояния

### Опубликовано (GitHub Releases)
- **Pre-Release 0.13** — тег `Pre-Release-0.13` → `435b491` (2026-11-30). Движок **winws2 1.0.8** (657 920 B, SHA-256 `9118b6b6…bed6`). 8 pretty-ассетов; все хэши/подпись сходятся; 13 тегов ↔ 13 релизов.
- Опубликованные 0.13-архивы и `release.json`/`.sig` на `main` не трогать: release immutable. Это источник для обновлений пользователей.
- `main` @ `d7b7854` (default) — 56 коммитов после тега (пост-релизные правки, в 0.13-ассеты не входят); в файлах всё ещё 0.13 и 1.0.8. Обновления идут по подписанному `release.json` = 0.13; fallback — `main/VERSION`.

### Готовится: 0.14 Pre-Release (НЕ опубликована)
- Ветка `exp/zapret2-1.0.9` @ `ad40bcf` = origin; содержит `main` как предка + 10 коммитов. Движок **winws2 1.0.9** (667 136 B, SHA-256 `9f03a077…ed2d`, lua_compat 6).
- В файлах `VERSION`, `core/config.py`, `version_info.txt`, `release.json` пока **0.13** — это намеренно: не бампать и не менять `main/release.json`/тег до готовности, иначе старые клиенты могут получить раннее уведомление о несуществующем обновлении.
- В README/AI_DOCS эта ветка описывается как **0.14 Pre-Release (в разработке)**; последний опубликованный — 0.13 на 1.0.8.
- `exp` уже синхронизирован с `main`; без явного разрешения владельца не merge в main и не менять публичные файлы версии.
- 16.12 в exp запушены 3 коммита: `d05c6cd` docs/STATE, `87e0017` pytest scope, `f2d6b3b` manifest asset names. `main`/тег/`release.json` не изменены.

## Проверки (2026-12-16; коммиты `d05c6cd`, `87e0017`, `f2d6b3b` после `ad40bcf`)
- `python -m pytest -q tests` → **558 passed**; `python -m pytest -q tools/security` → **47 passed**; 0 skipped/xfailed. `pytest --collect-only` без пути после `pytest.ini` → 603 (558+47), без `_analysis`.
- compileall OK; args golden OK (22 кейса); check_arg_file 11/11 + `--quoting` 5/5; js_bundle_check OK (12 parts, 230 175 B); status_contract OK; api_smoke OK (28 GET / 46 POST).
- CI для `f2d6b3b`: run `49789694951` success. Ранее: run `49696663886` (ad40bcf) и 4 предыдущих из HANDOFF — success.
- winws2 1.0.9 = official x86_64; 3 DLL и 6 stock Lua byte-identical official 1.0.9; `EXPECTED_ENGINE=1.0.9`, `EXPECTED_LUA_COMPAT=6`.
- Live desktop copy: `ad40bcf`, winws2 1.0.9; `zapret2` Running, `service_run.conf` (117 токенов) = текущей сборке args; live config default, WS выключен. После инцидента 16.12: DiscordFix восстановлен (enabled, .127, task Running, helper/DNS :53, 12 NRPT).

## Решения владельца (2026-12-16)
- 0.13 = 1.0.8 опубликован; 0.14 = 1.0.9 готовится и не должна всплыть как доступное обновление. `VERSION` пока 0.13.
- Для 0.14: `release.json.artifacts[].file` = фактическое pretty-имя GitHub; `canonical_file` = каноническое имя для `Windows build`/jsDelivr. Sidecar `.sha256` — без повторного `.zip` (новая схема). 0.13-манифест не менять.
- `games.json`: пользовательский файл дополняется новыми встроенными играми из `core/games.py`, не перезаписывается (GUI-апдейт его не трогает; `load_games` добавляет недостающие builtin в память, сохраняется при следующей записи).
- jsDelivr — резервный канал (сейчас GitHub основной). Ссылку на недоступный full EXE убрать, оставить portable/lite.
- `tools/ui/` и `presets/` не трогать — другой агент тестирует UI-варианты.
- `HANDOFF.md` удаляется из корня; старые документы помечаются HISTORICAL, актуал — здесь.

## Локальная чистка 2026-12-16
- Удалены: `logs/yt_quic_profile` (546 MB Chromium-профиль), старые `logs/` (остаток перенесён в `Zapret2-Internal/archive/repo-logs-before-2026-12-16`), `build/`+`dist/`+`portable/`+`lite/` (152 MB старых сборок), `.pytest_cache`, `__pycache__`, `debug_winws2.log`.
- `HANDOFF.md` → `_analysis/audit-2026-12-16/inputs/HANDOFF-before-cleanup.md`; `debug_winws2.log`/repo-log/incident-файлы сохранены в `_analysis/audit-2026-12-16/incident/`.
- Старый `_analysis` (кроме `audit-2026-12-16/` и активного `ui/`) — 709 MB — перенесён в `C:\Users\TheFirstNoob\Documents\Zapret2-Internal\archive\analysis-before-2026-12-16`.
- `tools/ui/` и `presets/` не тронуты. В рабочем дереве остались только новые `STATE.md`, `pytest.ini`, правки документации/релиз-гейта и untracked `tools/ui/` (см. git status).

## Активный research: YouTube WS + QUIC (приоритет владельца, 2026-12-16)
- Отчёты фазы 1: `_analysis/research/2026-12-16-youtube-ws/` (`00-CHARTER.md` … `05-SYNTHESIS.md`).
- **QUIC — обязательное условие результата** (владелец, 15:46; без QUIC TCP режется ТСПУ). CUA-замер реального Edge: 17/18 googlevideo-ресурсов по h3 (WS в live выключен), 46.4 МБ, t=245/737 — QUIC реально несёт медиа. При этом `browser_quic` показывает `default` — флаг-детектор не является доказательством QUIC.
- Механически WS — TCP-профиль и QUIC не использует; это объясняет, почему без QUIC он не даёт результата. Проверка QUIC возможна через Performance API страницы (CUA-снимок), но пока не встроена в UI.
- TCP-проверка на стенде 16.12: тот же googlevideo media URL — timeout с сервисом (WS off), connection reset голым и с manual legacy WS on (2×). h3 в реальном Edge работает (17/18). См. `07-ws-tcp-test.md`; это согласуется с «QUIC обязателен», curl без cookie — не полноценный browser A/B.
- План: сначала локальный harmlessness-тест (QUIC off × WS off/on) для безопасности, затем affected-данные и решение о default ON. До этого `youtube_ws_segment` остаётся OFF, default не менять.
- CDN / IPSets / AWS — отложены до отдельного решения.

## Открытые задачи (проверено заново; см. `_analysis/audit-2026-12-16/08-P2-RECHECK.md`)
- P2: WS-флаги не передаются в часть tester-путей (`core/tester.py:486-489, 578-592, 831-937`; `full_analyzer.py`; `recommend.py:290`).
- P2: engine guard — пустой `lua_compat_ver` даёт compatible=true; probe только `bin/winws2.exe` при fallback `root/winws2.exe`; gate не применяется в tester; `REQUIRED_LUA` неполон.
- P2/P3: `list-cdn-fix.txt` не подключён пресетами, но блокирует `ged.com.sg`; `blobs/README.txt` — реликт Zapret 1; `hosts.txt` mixed EOL/дата; live `presets/custom.txt` старый.
- P3: 21 tracked CRLF vs `.gitattributes`; 391 MB `.git`; stale stash/branch; `dist`/`__pycache__` удалены, старые сборки удалены.
- Не решено владельцем: как дополнять `games.json` в lite при ручном обновлении.

## Карта документации
- `AI_DOCS/AGENTS.md` — правила работы агентов; `AI_DOCS/README.md` — индекс (актуальные/исторические).
- Актуальные: `PROJECT_MAP.md`, `STRATEGY_GUIDE.md`, `ENGINEERING_NOTES.md`, `IPSETS_V3NILLA.md`, `PLAN_WEBVIEW2_FALLBACK.md`, `ARG_FILE_RESEARCH_2026-10-14.md`.
- История: отчёты/ready-документы 0.11–0.13, `RELEASE_NOTES_0.13.md` (официальные заметки), `RELEASE_CHECKLIST.md` (0.11), `rules.md` (0.11), `TEAM_PLAYBOOK.md`.
- Аудит 2026-12-16: `_analysis/audit-2026-12-16/` (00-CONSOLIDATED, 00-INCIDENT, 01–08).

## Инварианты, которые нельзя нарушать
- Не публиковать 0.14 и не менять release.json/tag/VERSION в main без готового релиза и решения владельца.
- Пользовательские файлы (`games.json`, `lists/*-user.txt`, `zapret2_config.json`, `presets/custom.txt`) не перезаписывать; `games.json` только дополнять builtin-играми.
- `presets/auto.txt` статичен; `custom.txt` генерируется тестером. Не править `presets/` в рамках UI/аудита без решения.
- Не запускать голый `pytest` до появления/проверки `pytest.ini`; тесты — только `python -m pytest tests tools/security`.
- Перед live-операциями (служба/DNS/hosts/task) — явное разрешение и восстановление состояния; не оставлять систему без обхода.
