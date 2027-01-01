# Breakerofcode73/Lua — аннотированные lab-копии (2027-01-01)

Источник: https://github.com/Breakerofcode73/Lua @ `0c6d5c4` (27.12.2026),
первоначально обсуждение Flowseal: https://github.com/Flowseal/zapret-discord-youtube/discussions/19241
(комментарии `discussioncomment-20074573` для tls_gen и `discussioncomment-19996052` для quic_gen, автор NotaPlayer1545).

**Статус: локальный lab-материал. В 0.14/default не подключён. LICENSE в источнике нет — код не для релиза/публикации.**

Это не готовые обходы и не стратегии: генераторы создают payload-блобы для `--lua-desync`-профиля. Их ценность без
подходящего профиля/сценария равна нулю. В A/B на 3 SNI-блокируемых сайтах (01.01.2027) старый
tls_gen дал тот же результат, что stock google_tls: 200/301/200. См. `../../reviews/2027-01-01-breakerofcode73-lua/`.

| Файл | Что это | Проверка на машине владельца | Вердикт |
|---|---|---|---|
| `tls_gen_legacy.lua` | старая tls_gen из комментария Flowseal (28912 B); не требует tls_keys | load OK, 8 fingerprints, 10 вызовов 0.016 CPU-с; live A/B: эффект как у stock google_tls | good lab tool; не в 0.14 |
| `tls_gen_v2.lua` | более новая tls_gen из клона (42202 B); требует tls_keys.lua | load OK с tls_keys; 8 fingerprints, ~20 мс/CH; live A/B не проводился | lab only; тяжелее |
| `tls_keys.lua` | пулы реальных X25519/NIST key_share для tls_gen_v2 | load OK; periodic timer 200 мс → interpreter не выходит сам | lab dependency |
| `quic_gen.lua` | QUIC Initial generator; вложение = клон | builder вернул 1200 B; нет extension 0x0039; live A/B не было | low priority |
| `udp_gen.lua` | UDP payload-генератор: STUN/TURN, DNS, NTP, DTLS, WireGuard, RakNet и др. | generation smoke: dns/stun/ntp/discord/wireguard/dtls OK; live A/B не было | lab tool; брать выборочно |

В шапке каждого файла добавлены комментарии: provenance, что проверено на локальной машине владельца 01.01.2027
(Windows, winws2 1.0.9, LuaJIT 2.1), вердикт. Логика исходников не менялась.

Не копировались (см. отчёты о причинах): `adaptive_engine*`, `domain*.lua`, `strategy_pack.lua`, `tgws_bypass.lua`, малые
стратегии-дубли и заведомо сломанные (`oob_split.lua`, `http_metodeol.lua`, `tcp_ts_negative.lua`, `write-test.lua` и т.п.).

Отчёты: `../../reviews/2027-01-01-breakerofcode73-lua/SUMMARY.md`, `adaptive.md`, `payloads.md`.
