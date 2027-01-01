# AI_DOCS — индекс документации

> Обновлено 2027-01-01. **Единый источник текущего состояния — [`../STATE.md`](../STATE.md).**
> Сейчас: опубликован **Pre-Release 0.14** (winws2 1.0.9); предыдущий релиз — **0.13** (winws2 1.0.8).

## Читать в таком порядке

1. [`../STATE.md`](../STATE.md) — статус, версии, решения владельца, открытые задачи.
2. [`AGENTS.md`](AGENTS.md) — правила работы агентов и инварианты.
3. [`PROJECT_MAP.md`](PROJECT_MAP.md) — карта кода и механизмов.
4. [`STRATEGY_GUIDE.md`](STRATEGY_GUIDE.md) — методика и параметры (актуально для 1.0.9).
5. [`ENGINEERING_NOTES.md`](ENGINEERING_NOTES.md) — источники, история решений, «не переоткрывать».
6. [`IPSETS_V3NILLA.md`](IPSETS_V3NILLA.md) — ipset-база и правила обновления.
7. [`PLAN_WEBVIEW2_FALLBACK.md`](PLAN_WEBVIEW2_FALLBACK.md) — WebView2 preflight/fallback.
8. [`ARG_FILE_RESEARCH_2026-10-14.md`](ARG_FILE_RESEARCH_2026-10-14.md) — механизм `@conf`.

## Актуальные документы

| Файл | Что это |
|---|---|
| [`AGENTS.md`](AGENTS.md) | правила работы и границы состояния (0.14) |
| [`PROJECT_MAP.md`](PROJECT_MAP.md) | карта кода; обновлена под 0.14 |
| [`STRATEGY_GUIDE.md`](STRATEGY_GUIDE.md) | методика/параметры; версии движка сверены с 1.0.9 |
| [`ENGINEERING_NOTES.md`](ENGINEERING_NOTES.md) | справочник источников/истории; раздел 1.0.9 добавлен 2026-12-16 |
| [`IPSETS_V3NILLA.md`](IPSETS_V3NILLA.md) | правила ipset; актуальность данных проверять по `STATE.md` |
| [`PLAN_WEBVIEW2_FALLBACK.md`](PLAN_WEBVIEW2_FALLBACK.md) | WebView2 fallback (реализовано; остались ручные проверки) |
| [`ARG_FILE_RESEARCH_2026-10-14.md`](ARG_FILE_RESEARCH_2026-10-14.md) | справка по синтаксису/ловушкам `@conf` |

## HISTORICAL — не текущие инструкции

Следующие документы сохранены как история/аудит. Они не описывают актуальную 0.14 и не должны использоваться как руководство:
- [`RELEASE_NOTES_0.14.md`](RELEASE_NOTES_0.14.md) — официальные заметки опубликованного 0.14 (1.0.9, 2027-01-01).
- [`RELEASE_READINESS_0.14.md`](RELEASE_READINESS_0.14.md) — подготовка/выпуск 0.14.
- [`RELEASE_NOTES_0.13.md`](RELEASE_NOTES_0.13.md) — официальные заметки опубликованного 0.13 (1.0.8).
- [`RELEASE_READINESS_0.13.md`](RELEASE_READINESS_0.13.md) — подготовка/выпуск 0.13 (1.0.8).
- [`RELEASE_READINESS_0.11.md`](RELEASE_READINESS_0.11.md), [`RECHECK_2026-11-15.md`](RECHECK_2026-11-15.md) — 0.11/0.11.1.
- [`TECH_AUDIT_2026-11-14.md`](TECH_AUDIT_2026-11-14.md), [`UPSTREAM_SYNC_2026-11-14.md`](UPSTREAM_SYNC_2026-11-14.md) — аудит/синхронизация 2026-11-14.
- [`RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) — чеклист эпохи 0.11 (1.0.7); для 0.14 см. `RELEASE_READINESS_0.14.md`.
- [`rules.md`](rules.md) — правила эпохи 0.11 (дублирует AGENTS).
- [`TEAM_PLAYBOOK.md`](TEAM_PLAYBOOK.md) — старый плейбук durable-команды (ROSTER/CONTEXT-PACK не актуальны).
- [`YOUTUBE_VIDEO_STALL_2026-11.md`](YOUTUBE_VIDEO_STALL_2026-11.md) — историческое расследование 2026-11; не текущий статус.

## Состояние (кратко; истина — STATE.md)

- Опубликовано: Pre-Release 0.14, тег `Pre-Release-0.14` → `d065ae7` (2027-01-01), winws2 1.0.9 (667 136 B, `9f03a077…ed2d`, lua_compat 6), 8 pretty-ассетов, подпись `50DCECF29451`.
- Предыдущий релиз: Pre-Release 0.13, тег `435b491` (2026-11-30), winws2 1.0.8 (657 920 B, `9118b6b6…bed6`).
- `VERSION`, `core/config.py`, `version_info.txt`, `release.json` = 0.14; `main` содержит 0.14-релиз. `exp/lua-youtube` — отдельная lab-ветка.
- Тесты на релизном HEAD: 615 passed + 47 security; гейты зелёные.

## Чувствительные данные

Регион/провайдер/публичные IP и локальные сетевые детали в репозиторий не писать. Сырые измерения — только в gitignored `_analysis/`; в репо — обезличенные выжимки. `logs/yt_quic_profile` — браузерный профиль, не коммитить/не архивировать.

## Аудит 2026-12-16

`_analysis/audit-2026-12-16/`: `00-CONSOLIDATED.md`, `00-INCIDENT.md`, `01-docs.md` … `08-P2-RECHECK.md` (перепроверка P2 после уточнения владельца).
