# Passive Lua probes (draft, from SOL wave2, 2026-11-30)

Эти файлы — **черновики из старых отчётов SOL**, перенесённые в exp-зону как исходная точка. Они не подключены ни к одному пресету/лаунчеру и не проверены на живом winws2 1.0.9 (это следующий шаг).

- `phase_trace.lua` — TCP-наблюдатель: SYN → SYN-ACK → tls_client_hello → первый входящий data → RST/FIN. Только VERDICT_PASS, пакеты не меняет.
- `quic_phase_shadow.lua` — UDP-наблюдатель: исходящий quic_initial → любой входящий UDP. Это не подтверждение h3.
- `stall_watch.lua` — полный наблюдатель соединения (весь поток, пока он жив): фазы + bytes + `data_gap` только при паузе между **входящими** payload-пакетами >= `gap_ms` (по умолчанию 2000 мс), прогресс раз в `progress_s` (30 с), `rst`/`fin`. Пакеты не меняет. Нужен `--writable=<dir>`: пишет `WRITABLE/stall_watch.log`; без него — DLOG (только при debug).

Как подключать (только в изолированном тестовом conf, не в live):
```
--lua-init=@lua/zapret-lib.lua
--lua-init=@lua-lab/probes/phase_trace.lua
...
--lua-desync=phase_trace
```

Для наблюдателя нужны оба направления и `payload=all`; профиль не должен перехватывать поток раньше штатной стратегии. См. ограничения в `../HYPOTHESES.md` и старых отчётах SOL: SYN-ACK != Established, первый data != ServerHello, не видимый RST != причина.
`stall_watch.lua` — пишет только входящие data_gap (направление out больше не считается паузой видео). 24.12 проверен на живом winws2 1.0.9: видит QUIC googlevideo, first_data, progress, fin.