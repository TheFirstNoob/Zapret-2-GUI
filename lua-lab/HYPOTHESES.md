# Гипотезы и идеи — Lua Lab (2026-12-24)

Опоры: старые отчёты `Zapret2-Internal/agent-reports/` (30.11.2026, SOL + DeepSeek, wave1/wave2), наш разбор YouTube WS 16.12.2026, PR bol-van/zapret2#399 (rxdesync), текущие настройки пользователя. Ниже — **не результаты**, а очередь проверок.

## Уже проверялось / известно (не повторять вслепую)

- `wssize` legacy (`wssize_compensate` + `wssize:wsize=1:scale=1`) и `wssize_fixer` 1.0.9; CUA-сравнение на 360p — паритет, устойчивого выигрыша не показано; `youtube_ws_fixer` сейчас default true, но сегмент выключен (`youtube_ws_segment=false`).
- `wssize-retry.lua` (`wssize_first_retry`) — в старом scratch-тесте пользы не показал, риск активного RST; `quic-upgrade.lua` — без пользы в старом scratch-тесте.
- 16.12: CUA-замер реального Edge — 17/18 googlevideo-ресурсов h3, WS выключен; QUIC обязателен для результата; WS-сегмент — TCP/443-дополнение, не лечение QUIC.
- `rxdesync` (PR #399) — **закрыт 01.01.2027 без merge**. bol-van проверил: `window_guard` не прячет 3 байта `16 03 [1-3]` при штатном scale 8–10 (`th_win=1` → 256–1024 B, а нужно ≤2 B); `zwp_split` (`th_win=0`) на Linux-серверах (включая Google) упирается в zero-byte TCP persist probe, 1-байтовый ZWP был только у Windows-стека. Не повторять.

## Tier 0 — наблюдение (пакет не меняем)

| ID | Идея | Откуда | Что даёт |
|---|---|---|---|
| O1 | `phase_trace` — SYN → SYN-ACK → TLS ClientHello → первый входящий data → RST → FIN; метки в DLOG | SOL wave2 | Где именно обрыв: до CH, после CH, до ServerHello, в data |
| O2 | `quic_phase_shadow` — исходящий `quic_initial` → любой входящий UDP → (вне Lua) h3/браузер | SOL wave2 | Есть ли QUIC-ответ; не путать с h3 |
| O3 | `quic_gate`/`sol2_tcp_phase` — альтернативная разметка с `cap`, per-instance state | SOL wave2 | Сверка O1/O2, ловля повторов |
| O4 | Собрать статистику обрывов: секунда старта, TTFB, протокол h3/HTTP, IP/ASN, объём, retrans/RST | синтез 30.11 + наш 16.12 | Отделить QUIC-проблему от TLS/CH/ServerHello и от середины потока |

## Tier 1 — управление существующими инстансами (наименьший риск)

| ID | Идея | Откуда | Как проверить |
|---|---|---|---|
| A1 | `ch_shape_cond` — условие выбора fake/split по длине/форме ClientHello (в т.ч. post-quantum CH >1448 Б) | DeepSeek wave2 | DLOG на CH; разные CH → разные stock-инстансы |
| A2 | `semantic_split` — резать ClientHello по границе SNI/расширения, а не по `midsld` | DeepSeek wave2 | Один TLS-поток; сверить seq/серверный сертификат/20 проб |
| A3 | `adaptive_fake` — эскалация варианта fake после RTO/повтора | DeepSeek wave2 | Сначала DLOG повторов; вариант переключать только после N |
| A4 | `wssize_fixer` / legacy — параметры `wsize`, `scale`, cutoff; сравнить с новым `wssize_compensate` Flowseal (C1) | наш 16.12 + старые волны | Только если O1 указывает на CH/ServerHello/окно; A/B один параметр |
| A5 | ~~`window_guard` / `zwp_split` (PR #399)~~ — **REJECTED 01.01.2027** | PR #399 closed (unmerged) | Не тестировать: window_guard не обходит scale; zwp_split не работает с Linux zero-byte persist probe |
| A6 | Выбирать `wssize` только для TCP-потоков с признаками проблемы (размер CH/поведение); default-ветку не трогать | синтез | Сначала O1/A1; без условия не включать |

## Tier 2 — активные Lua-механики (риск выше)

| ID | Идея | Откуда | Основной риск |
|---|---|---|---|
| B1 | `tail_resplit` — пере-сегментировать середину TCP-потока после N байт/пакетов | DeepSeek wave2 | Меняет данные в полёте; может ломать TLS-записи/увеличивать CPU; только после видео-метрик |
| B2 | `quic_v2_decoy` / `quic_pad_ver` — копия QUIC Initial с v2-заголовком | DeepSeek wave2 | Сервер может ответить Version Negotiation; старый quic-upgrade уже не помог |
| B3 | `wssize_first_retry` / `wssize_first_retry`-адаптации | Flowseal / C2 | Активный RST-инжект; старый scratch без пользы |
| B4 | `datasync`/`syndata`/phased fake/send:delay и прочие stock-рычаги для QUIC/TLS | DeepSeek wave1/2 | Смешивать с текущим default без данных не стоит; сначала O1/O4 |
| B5 | Своя Lua-логика окна (например, только на SYN и до ServerHello, затем отпускать окно) | PR #399 / наш анализ | Сложность state machine; возможны stall/retrans; не для default |

## Что нужно проверить первым

> Перед тестом любого пункта — [EVIDENCE-GATES.md](EVIDENCE-GATES.md): кейс → проверка на бумаге/prior art → измеримый прогноз → мини-опыт → подтверждение. Без воспроизводимого кейса пункт остаётся в backlog.

1. O1/O2 + O4. Без фазовой картины не выбирать активную стратегию.
2. Если CH/ServerHello: A1/A2/A4. Если QUIC: O2, затем B4/B2. Если середина потока: B1.
3. Только после этого — PR #399-подобные окна и прочие тяжёлые идеи.

## Старые отчёты (локально, не в git)

- `Zapret2-Internal/agent-reports/synthesis.md`, `wave2/synthesis.md` — сводки волн 1–2.
- `wave2/sol-1-wave2.md`, `wave2/sol-2-wave2.md` — observer-эскизы (`phase_trace`, `quic_phase_shadow`).
- `wave2/deepseek-1-wave2.md` — `semantic_split`, `adaptive_fake`, `quic_pad_ver`.
- `wave2/deepseek-2-wave2.md` — `ch_shape_cond`, `quic_v2_decoy`, `tail_resplit`.
- `_analysis/research/2026-12-16-youtube-ws/` — механизм 0.14, CUA h3, решение по default, C1–C5.