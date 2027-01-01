# STATE — Zapret 2 GUI

> Обновлено: 2027-01-01. Это единственный вход в текущее состояние проекта. Документы в `AI_DOCS/` — правила/история; если они противоречат этому файлу или git — истина здесь и в коде.

## Состояния

### Опубликовано (GitHub Releases)
- **Pre-Release 0.14** — тег `Pre-Release-0.14` → коммит `d065ae7` (2027-01-01; [Release](https://github.com/TheFirstNoob/Zapret-2-GUI/releases/tag/Pre-Release-0.14)), движок **winws2 1.0.9** (667 136 B, SHA-256 `9f03a077…ed2d`, lua_compat 6). 8 pretty-ассетов; подпись `50DCECF29451`; `release.json`/`.sig` = 0.14 (подпись и digest'ы ассетов проверены, jsDelivr отдаёт 0.14). Главное: движок 1.0.9 + stock Lua, YouTube WS на `wssize_fixer` по умолчанию, opt-in `youtube_stall_watch`, engine/Lua guard, надёжный in-app update, свежий ipset.
  - Full: `Zapret2GUI-Full-PyInstaller.zip` = 22 220 463 B, `d97f101f…d00316`; portable: `Zapret2GUI-portable-Recommended.zip` = 18 737 142 B, `9efdef82…4e04b8a`; lite: `Zapret2GUI-lite-CMD.zip` = 1 843 564 B, `6e75eef2…3404026`.
  - Релиз immutable: 0.14-архивы/`release.json`/`.sig`/тег не менять. Release notes — `AI_DOCS/RELEASE_NOTES_0.14.md`, отчёт — `AI_DOCS/RELEASE_READINESS_0.14.md`.
- **Pre-Release 0.13** — тег `435b491` (2026-11-30), winws2 1.0.8 (657 920 B, `9118b6b6…bed6`); 0.13-архивы/манифест/тег не трогать.
- `main` содержит 0.14 + пост-релизные доки; `VERSION`, `core/config.py`, `version_info.txt`, `release.json` = 0.14. `exp/lua-youtube` — отдельная lab-ветка; `lua-lab/` в main не переносить.

### Что дальше (после 0.14)
- Рекомендованный порядок (согласован 01.01): **P1** — история проверок: сохранять сводку диагностики и показывать diff «что изменилось с прошлого прогона» (локально, без авто-отправки), плюс локальная сводка по `stall_watch.log`; **P2** — тесты-регрессии на пропагацию флагов и точечная чистка (`server/api_update.py` — мёртвый участок после `stop_for_update`, дубли stop/unload); **P3** — подготовка к upstream 1.1.0; **P4** — новые Lua-гипотезы только по G0-кейсу (`lua-lab/EVIDENCE-GATES.md` в `exp/lua-youtube`).
- **Upstream 1.1.0 ещё не вышел** (на 01.01.2027 `master` = `c97a913`, 119 коммитов после v1.0.9; в `docs/changes.txt` уже раздел 1.1.0; `LUA_COMPAT_VER` остался 6). После тега: winws2 + stock `lua/` **парой** (lib+auto), `EXPECTED_ENGINE` 1.0.9→1.1.0, тесты, args_golden/check_arg_file, live smoke. `zapret-checker` в GUI не тащить (Cygwin/fork, ASLR-костыль).
- **Lab:** `exp/lua-youtube` — `lua-lab/` (G0–G5 ворота, обзоры, Breakerofcode73, PR #399). `tls_gen`/`udp_gen`/`quic_gen` — только lab, в 0.14 не входят. PR #399 закрыт без merge (window_guard/zwp_split не работают).
- **Live:** копия на рабочем столе (`...\zapret2_gui`) на момент релиза — 0.13; `zapret2`/WinDivert Running, `service_run.conf` исходный (4328 B, SHA `9A6E3647…`). Live не синхронизирован с 0.14 — синк отдельно, точечно и с бэкапом, по решению владельца.

## Проверки (2027-01-01, релизный HEAD)
- `python -m pytest -q tests` → **615 passed**; `python -m pytest -q tools/security` → **47 passed**; 0 skipped/xfailed; `compileall` OK.
- `args_golden compare`, `check_arg_file` 11/11 + `--quoting` 5/5, `js_bundle_check`, `status_contract`, `api_smoke`, `git diff --check` — OK.
- CI на `eadebc8` (до релизного коммита) — success; CI релизного коммита `d065ae7` — **success**. После публикации проверены: 8 pretty-ассетов, SHA-256/digest'ы совпадают с `release.json`, подпись манифеста валидна, тег указывает на `d065ae7`, jsDelivr отдаёт `release.json` 0.14.
- Движок 1.0.9 = official x86_64; 3 DLL и 6 stock Lua byte-identical 1.0.9; `EXPECTED_ENGINE=1.0.9`, `EXPECTED_LUA_COMPAT=6`.
- Аудит 0.14 (независимый + свой): блокеров нет. Исправлено до релиза: lite WS-батники → stock `wssize_fixer`; автосохранение `toggleYoutubeWs`/`toggleYoutubeWsFixer`; `REQUIRED_LUA` + `stall_watch.lua`; статическая проверка имён `--lua-desync` fail-open при динамической регистрации; уточнён охват захвата (74 goog.json + 4 локальных GGC-префикса) в UI/доках; `tests/test_updater_runtime.py` — фикстуры 0.14→0.15.
- `stall_watch` пишет host/IP по замыслу (opt-in, UI предупреждает, лог локальный и не отправляется); при публикации лога — осознанно.
- Ключ подписи: офлайн-файл в профиле владельца (вне репозитория); отпечаток `50DCECF29451` совпал с PUBKEY. Путь в репозиторий не записывать.

## Решения владельца
- 01.01.2027: 0.14 выпускается после контрольной проверки changelog и аудита; ключ подписи — у владельца вне репозитория.
- 01.01.2027: план после 0.14 — история проверок/дифф, затем тесты/чистка, затем подготовка к 1.1.0; новые Lua-гипотезы только при воспроизводимом кейсе.
- 22.12: 0.14 = 1.0.9; `youtube_ws_fixer=true` default; A/B ipset не требуется; QUIC-путь не решён — только подсказка.
- 26.12: в main влит только 0.14-код (squash `9cca311`) без `lua-lab/`; lab-доки — в `exp/lua-youtube`.
- 16.12: пользовательские файлы не перезаписывать; `tools/ui/` и `presets/` не трогать (другой агент); `release.json.artifacts[].file` = pretty-имя, `canonical_file` = имя из `Windows build`; sidecar без `.zip`.
- 25.12: `youtube_stall_watch` — opt-in, локальный лог, без автоотправки, не фикс; 78 IPv4-префиксов = 74 Google + 4 GGC.

## Инварианты
- Релизы immutable: 0.14-архивы/`release.json`/`.sig`/тег не менять; 0.13 тоже.
- Пользовательские файлы (`games.json`, `lists/*-user*.txt`, `zapret2_config.json`, `presets/custom.txt`) не перезаписывать; `games.json` только дополнять builtin-играми.
- `presets/auto.txt` статичен; `custom.txt` генерируется тестером; `tools/ui/` не трогать.
- Тесты — только `python -m pytest tests` / `tools/security` (`pytest.ini` исключает `_analysis`); live-действия — только с разрешения и с восстановлением состояния.
- GitHub-пин в hosts: `185.199.108.133` (21.12.2026); `hosts.txt` CRLF, дата 2026-12-21.
- `youtube_ws_segment=false` default; `youtube_ws_fixer=true` (legacy — opt-out); A/B-выигрыш fixer не доказан; `youtube_stall_watch=false` default.
- Ключ подписи в репозиторий не коммитить; отпечаток `50DCECF29451`.

## Карта документации
- `AI_DOCS/AGENTS.md` — правила; `AI_DOCS/README.md` — индекс; истина состояния — этот файл.
- Актуальные: `PROJECT_MAP.md`, `STRATEGY_GUIDE.md`, `ENGINEERING_NOTES.md`, `IPSETS_V3NILLA.md`, `PLAN_WEBVIEW2_FALLBACK.md`, `ARG_FILE_RESEARCH_2026-10-14.md`.
- История: `RELEASE_NOTES_0.14.md`, `RELEASE_READINESS_0.14.md`, 0.13/0.11 доки, `RELEASE_CHECKLIST.md` (0.11).
- Аудит 2026-12-16 — `_analysis/audit-2026-12-16/`; исследовательские заметки — вне репозитория.
