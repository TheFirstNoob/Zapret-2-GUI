# Changelog

> Полный список изменений. Сравнение коммитов:
> https://github.com/TheFirstNoob/Zapret-2-GUI/compare/Pre-Release-0.10...Pre-Release-0.11
> 0.11.1: https://github.com/TheFirstNoob/Zapret-2-GUI/compare/Pre-Release-0.11...Pre-Release-0.11.1
> 0.12: https://github.com/TheFirstNoob/Zapret-2-GUI/compare/Pre-Release-0.11.1...Pre-Release-0.12
> 0.13: https://github.com/TheFirstNoob/Zapret-2-GUI/compare/Pre-Release-0.12...Pre-Release-0.13
> Релиз 0.13: https://github.com/TheFirstNoob/Zapret-2-GUI/releases/tag/Pre-Release-0.13
> Релиз: https://github.com/TheFirstNoob/Zapret-2-GUI/releases/tag/Pre-Release-0.12

## Pre-Release 0.14 (в разработке; не опубликована) — winws2 1.0.9

> Статус ветки `exp/zapret2-1.0.9`: 0.14 готовится; опубликованный релиз — 0.13 (winws2 1.0.8). `VERSION` в файлах пока 0.13 намеренно — чтобы не анонсировать 0.14 до готовности. Включает также исправления `main` после 0.13.

- Обновлён движок winws2 до **1.0.9**: stock `wssize_fixer`, `--interpreter`, `-#` prefix, `applist`, обновлённый `standard_success_detector`; наши Lua-файлы синхронизированы с 1.0.9, `wssize-compensate.lua`/`zapret-custom.lua` сохранены.
- Исправлена совместимость YouTube WS-сегмента с 1.0.9: собственный `--wf-raw-filter` больше не добавляется (1.0.9 объединяет его по AND).
- YouTube WS: добавлен opt-in переключатель `youtube_ws_fixer` — stock `wssize_fixer` 1.0.9 вместо legacy `wssize_compensate`; по умолчанию выключен (legacy), действует только при включённом сегменте.
- Engine/Lua compatibility guard: версия winws2, lua_compat_ver, SHA256 и проверка обязательных Lua в /api/app-info, «О программе» и диагностике.
- Auto preset: в общий HTTP-профиль добавлен `http_reply` в `--payload`, чтобы новый `standard_success_detector` 1.0.9 реально видел HTTP-ответ (подтверждено debug-логом: `http reply code 301` → `automate: success detected`).
- Release-инфраструктура 0.14: `release.json.artifacts[].file` = pretty-имя GitHub, `canonical_file` = каноническое имя; release gate проверяет оба. Sidecar — `.sha256` без `.zip`; 0.13-манифест не меняется.
- Тестовая безопасность: добавлен `pytest.ini` (`testpaths = tests tools/security`, `norecursedirs`), чтобы bare `pytest` не импортировал live-скрипты `_analysis`; live-скрипты отключены (`.disabled`).
- Тестер: флаги YouTube WS (`youtube_ws_segment`/`youtube_ws_fixer`) теперь доходят до всех под-прогонов (CDN-верификация, blob probe, recheck, full analysis) — раньше часть из них теряла режим WS. Добавлены регрессионные тесты; 568 passed + 47 security.
- Engine guard: пустой `lua_compat_ver` больше не даёт `compatible=true`; `winws2.exe` ищется и в `bin/`, и в корне (как в контроллере); `ws_fixer` в тестере блокируется на несовместимом движке; `REQUIRED_LUA` дополнен `zapret-custom.lua` и `wssize-compensate.lua`.
- YouTube WS launcher: `--wf-tcp-empty`/`--ipcache-hostname` в раздельной форме (`--opt\n0`) теперь снимаются вместе со значением; в «О программе» показан `engine_sha256`; `api_smoke` проверяет `/api/app-info`; удалена мёртвая ветка WS-теста.
- Данные/доки: `list-cdn-fix.txt` больше не считается bundled (не подключён к пресетам и не даёт ложное «уже в обходе»); `blobs/README.txt` переписан по фактическому инвентарю; `hosts.txt` нормализован в CRLF и дата 2026-12-08, README про Discord hosts исправлен; lite README перечисляет `games.json`, `lists\*user*.txt`, `lists\games\`, `list-games.txt`, `list-include-all.txt` при ручном обновлении; worktree EOL выровнен под `.gitattributes` (21→0).
- Проверки/чистка 16.12: `check_arg_file` сравнивает весь вывод dry-run (не только summary), CI запускает `--quoting`; `args_golden` покрывает WS legacy/fixer (24 кейса); pytest изолирован от repo `logs/zapret2.log`; добавлен тест TLS-записей `tls_clienthello_*`; 21 неиспользуемый payload сохранён (ошибочное удаление отменено, файлы восстановлены из git; не удалять без отдельного решения); убран устаревший stash/ветка, `.git` сжат до 295 MiB.
- IPset-база 0.14: `lists/ipset-all.txt.gz` заменена на свежий Flowseal PR #19737 list — 34859 CIDR (27201 v4 + 7658 v6), включая AS396982 Google Cloud; ранее 26441 CIDR. Включается отдельно через «Общий IP-обход».
- Надёжность in-app обновлений (0.14+): self-update bat сбрасывает `PYINSTALLER_RESET_ENVIRONMENT=1` (PyInstaller ≥6.9 иначе переиспользует старую `_MEI` → `Failed to load Python DLL`); перед обновлением пишется `updates/pending_update.json` (профиль + состояние обхода), служба и controller останавливаются, WinDivert выгружается **всегда** (не только при смене файлов), после рестарта `finish_update_restore()` восстанавливает профиль и запускает службу с новыми args (или controller), при сбое журнал остаётся для повтора. В `_ensure_data_dir` добавлена безусловная выгрузка драйвера.

## Pre-Release 0.13 (2026-11-30) — YouTube-сегмент и QUIC-диагностика

### Главное
