# 2026-12-25 — реализация YouTube stall-watch toggle в 0.14

## Что добавлено
- config: youtube_stall_watch (default False) + API config get/save + UI checkbox «YouTube: диагностика обрывов» (честная подпись: эксперимент, не фикс, проверено мало).
- core: lua/stall_watch.lua (YouTube-only host filter, readable IP, tag режима WS), core/youtube_watch_ranges.py (Google IPv4 + наблюдаемые GGC prefixes, 78 ranges), transform_youtube_stall_watch в args_transforms.
- launch: flag прокинут через build_args_from_preset / controller.start / api_service.prepare_service_args / api_control / diagnostics / update_restore / api_update.
- UI/JS: load/save/collect/svcInstall/revert/pending diff + change listener.

## Что важно при реализации
- Старый прототип добавлял глобальные --wf-tcp-in 443 / --wf-udp-in 443 (все сайты). В 0.14 их нет.
- Входящий 443 добавляется через --wf-raw-part=@runtime/youtube_stall_watch.wf: inbound and (tcp.SrcPort==443 or udp.SrcPort==443) and (диапазоны ip.SrcAddr). Raw-part объединяется по OR с базовым фильтром.
- WinDivert имеет лимит инструкций: полный набор 132 goog.json + 4 GGC → ERROR_INVALID_PARAMETER 87. Экспериментально: 80 Google + 4 GGC (84) OK, 85 → ERR87; оставлено 74 Google + 4 GGC = 78 с запасом. Приоритет: 74.125/16, 173.194/16, 209.85.128/17, 142.250/15, 172.217/16, 216.58.192/19, 108.177/17, 172.253/16, 216.239.32/19, 172.102.8/21, 172.110.32/21, затем остальные; GGC: 178.66.83/24, 78.37.65/24, 217.116.142/24, 178.157.128/18.
- Проверка прямым WinDivertOpen после правки: OK (err 0, filter 6830 B).
- В observer попадают только YouTube-домены (host фильтр в Lua): youtube*, googlevideo.com, ytimg, ggpht, youtu.be, jnn-pa.googleapis.com.
- Прочие Google-домены не логируются (в runtime-тесте curl www.google.com и example.com не добавили строк, 6→6).

## Runtime-тест (временная подмена live service_run.conf; затем возвращено)
- service Running, curl https://rr5---sn-5hne6nsz.googlevideo.com/ → 404, TLS OK.
- log: flow_start id=1 proto=tcp host=rr5---sn-5hne6nsz.googlevideo.com ip=74.125.100.74 tag=ws_off; ch len=480; first_data in 1388; sh 1388; fin.
- Это подтвердило, что scoped raw-part реально доставляет входящие данные без --wf-tcp-in.
- После теста восстановлен оригинальный service_run.conf: 4328 B, hash 9A6E3647…, service Running.

## Ограничения
- IPv4-only: IPv6 Google traffic не покрыт (на машине нет IPv6 default route).
- 78 диапазонов — приоритетный subset, не полный goog.json; часть редких Google prefix не покрыта. GGC ranges — только наблюдаемые.
- WinDivert видит inbound 443 только по Google-префиксам; Lua дополнительно фильтрует по YouTube-доменам. Non-YouTube Google traffic может попасть в WinDivert-фильтр, но не логируется и не изменяется.
- Это диагностика для сбора статистики, не стабилизация/фикс.
