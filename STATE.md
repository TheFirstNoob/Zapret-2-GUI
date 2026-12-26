# STATE — Zapret 2 GUI

> Обновлено: 2026-12-26. Это единственный вход в текущее состояние проекта. Документы в `AI_DOCS/` — правила/история; если они противоречат этому файлу или git — истина здесь и в коде.

## Состояния

### Опубликовано (GitHub Releases)
- **Pre-Release 0.13** — тег `Pre-Release-0.13` → `435b491` (2026-11-30). Движок **winws2 1.0.8** (657 920 B, SHA-256 `9118b6b6…bed6`). 8 pretty-ассетов; все хэши/подпись сходятся; 13 тегов ↔ 13 релизов.
- Опубликованные 0.13-архивы и `release.json`/`.sig` на `main` не трогать: release immutable. Это источник для обновлений пользователей.
- `main` @ `9cca311` (default; 26.12 fast-forward до `exp/zapret2-1.0.9`) — содержит весь 0.14-код, youtube_stall_watch и path-check cleanup, winws2 1.0.9. Публичные `VERSION`/`release.json` всё ещё 0.13, поэтому канал обновлений не изменился: обновления идут по подписанному `release.json` = 0.13; fallback — `main/VERSION`.

### Готовится: 0.14 Pre-Release (НЕ опубликована)
- Ветка `exp/zapret2-1.0.9` == `main` == `9cca311` (origin; 26.12 fast-forward) — весь 0.14-код (16–22.12: engine guard, manifest, WS, ipset, hosts, UI hint). Движок **winws2 1.0.9** (667 136 B, SHA-256 `9f03a077…ed2d`, lua_compat 6).
- В файлах `VERSION`, `core/config.py`, `version_info.txt`, `release.json` пока **0.13** — это намеренно: не бампать и не менять `main/release.json`/тег до готовности, иначе старые клиенты могут получить раннее уведомление о несуществующем обновлении.
- В README/AI_DOCS эта ветка описывается как **0.14 Pre-Release (в разработке)**; последний опубликованный — 0.13 на 1.0.8.
- `main` и `exp` синхронны (9cca311); дальше — правки в exp и fast-forward в main по решению владельца. Публичные `VERSION`/`release.json`/тег не менять до финального релизного коммита.
- 16–22.12 в exp/main запушены: docs/STATE, pytest scope, manifest asset names, WS/QUIC research decision, tester WS-флаги, ipset, wssize_fixer default, hosts-пин, QUIC-подсказка. `main`/тег/`release.json` не изменены.

## Проверки (2026-12-26, HEAD 9cca311)
- `python -m pytest -q tests` → **612 passed**; `python -m pytest -q tools/security` → **47 passed**; 0 skipped/xfailed. `compileall` OK. Ранее на 22.12: 589+47. 
- args golden OK; check_arg_file 11/11 + `--quoting` 5/5; js_bundle_check OK; status_contract OK; api_smoke OK.
- CI для `9f45b14`: run `51012636335` success; для `75a4024`: run `50719931963` success; ранее `f2d6b3b` run `49789694951` success.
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

## Решение по пункту YouTube WS + QUIC (закрыто 2026-12-16)
- Отчёты: `_analysis/research/2026-12-16-youtube-ws/` (`00-CHARTER.md` … `08-DECISION.md`).
- **QUIC обязателен для результата**; `browser_quic` flag_state не является доказательством QUIC (на машине владельца `default` при реальном h3 17/18). **`youtube_ws_segment` остаётся OFF по умолчанию**; default-on только после отдельной реальной проверки QUIC в браузере. Существующие `false` не трогать.
- Подробности и итог: `08-DECISION.md`. CUA-замер реального Edge: 17/18 googlevideo-ресурсов по h3 (WS в live выключен), 46.4 МБ, t=245/737. TCP-curl к тому же URL: timeout с сервисом (WS off), reset голым и с manual legacy WS on. `browser_quic` показывает `default` при рабочем h3 — флаг-детектор не является доказательством QUIC.
- Проверка QUIC возможна через Performance API страницы (CUA-снимок), но пока не встроена в UI. До этого default не менять.
- CDN / IPSets / AWS — отложены до отдельного решения.

## In-app обновление 0.14+ (сделано 16.12)
- `core/update_restore.py`: snapshot профиля/состояния → `updates/pending_update.json`; stop service/controller; безусловная выгрузка WinDivert; после рестарта `finish_update_restore()` восстанавливает профиль, запускает службу с новыми args (reconfigure/fallback install) или controller; журнал переживает сбой и ретраится.
- `_update_self.bat`: `PYINSTALLER_RESET_ENVIRONMENT=1` (иначе PyInstaller ≥6.9 переиспользует старый `_MEI` → `Failed to load Python DLL`). `main._ensure_data_dir`: безусловная выгрузка WinDivert перед копированием данных.
- Решение владельца 19:35: 0.13 остаётся как есть (тег immutable); ручное обновление 0.13→0.14 допустимо; правим текущую ветку, чтобы дальнейшие обновления были корректными.
- Решение 21:16: IPset-база 16.12 заменена на свежий Flowseal list из PR #19737 (34859 CIDR, v4+v6, включая AS396982); включается отдельно через «Общий IP-обход»; A/B не проводился.

## Открытые задачи (проверено заново; см. `_analysis/audit-2026-12-16/08-P2-RECHECK.md`)
- ~~P2: WS-флаги не передаются в часть tester-путей~~ — ИСПРАВЛЕНО 16.12: `core/tester.py` (verify/blobs), `full_analyzer.py`, `server/recommend.py`, `server/tester_flow.py`; 6 регрессий в `tests/test_tester_ws_propagation.py`. Осталось: CDN A/B уже передавал флаги (тест).
- ~~P2: engine guard~~ — ИСПРАВЛЕНО 16.12: пустой `lua_compat_ver` даёт warning/`compatible=false`; `winws2.exe` fallback в корне; tester блокирует `ws_fixer` на неподходящем движке; `REQUIRED_LUA` +2 файла. Тесты: `test_engine_compat.py` (+4).
- ~~P2/P3: list-cdn-fix / blobs README / hosts EOL-дата / lite manual README~~ — ИСПРАВЛЕНО 16.12: `list-cdn-fix.txt` убран из bundled (не подключён к пресетам); `blobs/README.txt` переписан по инвентарю (+тест); `hosts.txt` — CRLF и дата 2026-12-08, README Discord-пины исправлены (+тест); lite README сохраняет `games.json`/списки игр (+тест). Осталось live `presets/custom.txt` (пользовательский файл, не трогаем) и P3.
- ~~P3: 21 tracked CRLF vs `.gitattributes`~~ — ИСПРАВЛЕНО 16.12: worktree выровнен под `.gitattributes` (остались только легитимные `-text` и eol=crlf файлы), restage чистый.
- ~~P3: check_arg_file / args_golden / логи тестов / дубли-блобы~~ — ИСПРАВЛЕНО 16.12: `check_arg_file --quoting` + полный вывод в сравнении; golden 24 кейса с `ws:default`/`ws:fixer`; pytest изолирован от repo-лога; TLS record test. 21 неиспользуемый payload ошибочно удалялся и восстановлен из git — хранить, без отдельного решения не удалять.
- ~~P3: stash/branch/.git~~ — 16.12: stash `agent-wip-launch-spot` (Sep 13, уже в коде) сохранён в `_analysis/research/stash-agent-wip-launch-spot.patch` и drop; удалена слитая ветка `exp/flowseal-compensate`; `git gc` → .git 295 MiB (история `Windows build` осталась).
- Ограничения (не блокеры): live `presets/custom.txt` — пользовательский файл, не трогаем; lite: `games.json` сохраняется вручную, новые builtin не мержатся автоматически.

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
- Решение 19.12: после Flowseal main 25e5ea9 (18.12) переключён default `youtube_ws_fixer=true` — stock `wssize_fixer` 1.0.9 вместо legacy `wssize_compensate`; legacy остаётся opt-out; A/B-выигрыш не доказан.
- 21.12: GitHub-пин в `hosts.txt` и системном hosts обновлён `151.101.66.132` → `185.199.108.133` (старый Fastly-пин с 30.08 имел jitter/таймауты); backup hosts — `_analysis/hosts-backup-2026-12-21-before-github-pin.txt`.
- Решение 22.12: A/B для нового `ipset-all` не требуется (список как есть, включается только «Общим IP-обходом» вручную); `youtube_ws_fixer=true` оставляем. Проблема QUIC-пути не решена — в UI добавлена подсказка и ссылка на диагностику QUIC; универсального фикса нет.

## 25.12 — YouTube stall-watch (0.14, opt-in)
- Добавлен переключатель `youtube_stall_watch` (default false) + UI-строка «YouTube: диагностика обрывов»: пишет локальный `logs/youtube_stall_watch/stall_watch.log` (host, IP, CH/SH, QUIC, bytes, gap, RST/FIN; только YouTube-домены).
- Inbound 443 захватывается не глобально, а через `--wf-raw-part` по 78 Google/GGC IPv4-префиксам (полный goog.json упирается в лимит WinDivert — ERROR_INVALID_PARAMETER 87; проверено прямым WinDivertOpen).
- Это диагностика для сбора пользовательских данных, не фикс; лог локальный, без автоотправки. Runtime-проверка: flow_start/ch/first_data/sh/fin для rr5---sn-5hne6nsz; google.com/example.com в лог не попали; после теста live-конфиг возвращён (hash 9A6E3647…, service Running).
- Проверки 25.12: 605 passed + 47 security; compileall, args_golden, check_arg_file(+quoting), js_bundle_check, status_contract, api_smoke — OK.
- 26.12: в main/exp влит код из exp/lua-youtube (squash `9cca311`) без `lua-lab/`: youtube_stall_watch + проводка + path_checks. Lab-доки остаются только на ветке `exp/lua-youtube`.
