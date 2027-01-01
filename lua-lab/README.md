# Lua Lab — YouTube experimental zone

> Ветка `exp/lua-youtube`, создана 2026-12-24 от `main` (`61d1077`). Это **не часть 0.14**: в `main` и `exp/zapret2-1.0.9` не мержить, релизные файлы не трогать.

## Зачем

Пользователь сообщает, что на его **текущих** настройках YouTube стал чаще обрываться. Текущий live-срез: профиль `default`, `youtube_ws_segment=false`, `game_filter_mode=off`, `ipset_catchall=false`, `discord_voice=false`, `autohostlist=false`, `winws2_debug=false`. Значит, базовый сценарий — обычные профили `default` без YouTube TCP-сегмента и без каких-либо тогглов. См. `BASELINE-2026-12-24.md`.

Цель — чисто Lua-механизмами искать, что можно сделать с обрывами YouTube: новые observer/condition/desync-идеи, сравнение с legacy `wssize_compensate` (Flowseal) и stock `wssize_fixer` 1.0.9, а также с экспериментом `rxdesync` из PR bol-van/zapret2#399. Не обещаем «фикс»: сначала фазовые данные, затем гипотезы.

## Границы

- В этой ветке работаем **только с Lua**: `lua-lab/` и отдельные тестовые конфиги/профили. Не правим `core/`, `server/`, `frontend/`, `presets/` и `lua/` штатных файлов без отдельного решения.
- Не меняем live-службу, live-конфиг и системные настройки без явной команды. Любой стенд — только отдельный, обратимый.
- Ничего отсюда не уходит в 0.14 автоматически; перенос в основную ветку — только после отдельного решения и A/B.
- Не смешивать несколько изменений в одном прогоне; фиксировать baseline, конфиг, число проб и метрики.
- Не повторять уже проверенное без нового основания (список — в `HYPOTHESES.md`: `wssize_fixer`, legacy compensate, CUA 360p, wssize-retry, quic-upgrade и т. п.).

## Карта

- [`BASELINE-2026-12-24.md`](BASELINE-2026-12-24.md) — что сейчас реально запущено и какие тогглы выключены.
- [`CDN-TSPU-MAP.md`](CDN-TSPU-MAP.md) — host → IP → PTR-кластер: сопоставление старых логов и инцидента 22:35 (кандидат: `ncamsa`/`tzamsa` плохие, локальный GGC хорош).
- [`UNRESOLVED-2026-12-24.md`](UNRESOLVED-2026-12-24.md) — два противоречия: «с логгером всё ок» и «QUIC+WS в Воронеже работает при мёртвом TCP».
- [`HYPOTHESES.md`](HYPOTHESES.md) — идеи из отчётов SOL/DeepSeek 30.11.2026, наши прежние находки и новые направления, с приоритетом.
- [`MEASUREMENT_PLAN.md`](MEASUREMENT_PLAN.md) — event-driven black box вместо 3-часового мониторинга.
- [`EXPERIMENT_PROTOCOL.md`](EXPERIMENT_PROTOCOL.md) — как планировать пробы и какие метрики писать, чтобы не спутать флак с эффектом.
- [`EVIDENCE-GATES.md`](EVIDENCE-GATES.md) — ворота G0–G5: когда идею вообще тестировать, а когда сразу в backlog; примеры PR #399, tls_gen, wssize.
- [`probes/`](probes/) — пассивные observer-черновики: `phase_trace.lua`, `quic_phase_shadow.lua` (из SOL) и `stall_watch.lua` (наш полный наблюдатель с ловлей mid-roll `data_gap`). Не подключены, live не проверялись.

- [`reviews/2027-01-01-breakerofcode73-lua/`](reviews/2027-01-01-breakerofcode73-lua/) — внешний аудит `Breakerofcode73/Lua` (31 файл, 01.01.2027): что рабочий, что мусор.
- [`external/breakerofcode73/`](external/breakerofcode73/) — аннотированные lab-копии полезных генераторов (`tls_gen_legacy`, `tls_gen_v2`, `tls_keys`, `quic_gen`, `udp_gen`); в 0.14/default не подключены.

## Важный контекст 22:35 (CDN/TSPU)

- Пойманный 22:35 stall — не окно: handshake не получал ServerHello, QUIC Initial тоже без ответа. Подробности: [`experiments/2026-12-24-2235-ip-block.md`](experiments/2026-12-24-2235-ip-block.md).
- Владелец напомнил контекст: РКН давит CDN (ТСПУ в Google-оборудовании, замена ресурсов); провалы зависят от даты ролика и копии CDN. Для СПб альтернатива — зарубежный CDN (Финляндия/Европа) без ТСПУ; в Воронеже/Ижевске все ближайшие CDN всё равно `rr` с ТСПУ.
- Поэтому `wssize`-эксперименты на этом инциденте **не при чём**. Следующее направление — выбор доступного CDN/маршрута, а не манипуляция окном.

## Первый шаг

1. Взять текущий baseline (default, все тоглы off) как контроль.
2. Собрать фазовую картину обрывов: где именно останавливается YouTube (QUIC/UDP, TCP SYN/ClientHello, ServerHello, первый data, обрыв посреди потока). Без этого активные идеи — гадание; отсюда первый кандидат — `phase_trace` + `quic_phase_shadow`.
3. По результату выбрать одну гипотезу из `HYPOTHESES.md` (начинать с наименее инвазивной) и сравнить с baseline и с двумя существующими WS-режимами (legacy compensate / stock fixer).
4. Записать результат в `experiments/` (шаблон: `EXPERIMENT_PROTOCOL.md`), показывать и обновлять выводы без подгонки под ожидание.