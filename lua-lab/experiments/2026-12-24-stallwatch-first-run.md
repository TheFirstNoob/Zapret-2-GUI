# 2026-12-24 — первый прогон stall_watch на живом трафике

Условия: текущий default, все тогглы off; временно добавлены `--wf-tcp-in 443`, `--wf-udp-in 443`, `--writable=...`, `--lua-init=@lua-lab/probes/stall_watch.lua` и `--lua-desync=stall_watch` в два Google-профиля (TCP TLS, QUIC).
Пользователь посмотрел пару роликов и пару Shorts; обрывов не было.

## Первый лог (до фикса)

- 25 988 B / 225 строк за ~9 минут → ~2.9 KB/мин, ~175 KB/час, ~4.2 MB/сутки; не гигабайты.
- events: flow_start 36, first_data 35, quic_initial 33, progress 14, ch 3, sh 2, fin 5, data_gap 95.
- googlevideo: 12 flow_start, все proto=udp/QUIC; TCP googlevideo в этом прогоне не встретился. 3 TCP CH (youtube.com и др.).
- 7 строк ломались из-за бинарного `peer` (IP в Lua — байтовая строка); убрал поле peer.
- все 95 data_gap имели `dir=out` — старый код считал паузу между любыми payload-пакетами; это не обязательно stall. Переделано: data_gap теперь только между входящими payload-пакетами, фаза для QUIC — `quic`.

## После фикса

- старый лог сохранён как `stall_watch.pre-fix-2138.log`; новый пишется в `stall_watch.log`.
- после перезапуска службы проверено: flow_start/ch/first_data/sh/fin для www.youtube.com пишутся корректно, без бинарного мусора.
- ждём естественный обрыв: время из рассказа пользователя + событие data_gap/timeout по входящим.
