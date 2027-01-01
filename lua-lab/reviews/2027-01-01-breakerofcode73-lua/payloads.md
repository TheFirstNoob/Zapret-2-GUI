# Аудит payload-генераторов и малых стратегий `breakerofcode73-lua`

- **Объект:** `breakerofcode73-lua`, commit `0c6d5c4` (2026-12-27); LICENSE отсутствует, README = `# Lua` + `scripts`.
- **Наш стек:** Zapret-2-GUI HEAD `eadebc8`, `bin/winws2.exe` v1.0.9 (7ed89108…, lua_compat 6), stock Lua 1.0.9.
- **Метод:** статический аудит: tree-sitter-lua, сверка вызовов со stock `lua/*.lua` и `docs/manual.en.md` 1.0.9, проверка LuaJIT-совместимости. **Ни один скрипт из клона не запускался**; выполнен только `winws2.exe --version`.

## 1. Краткий вердикт

1. **Почти все малые стратегии — не новый функционал, а ослабленные комбинации stock `fake` + `multisplit`/`fakedsplit`/`fakeddisorder`.** Наш default уже использует `fake:blob=google_tls:tcp_ts=-1000:repeats=…` и `multisplit:pos=1,midsld:seqovl=681:seqovl_pattern=google_tls` (`presets/default.txt:38-39,52-53,66-67,81-82`).
2. **Реально содержательны два генератора:** `tls_gen.lua` (с зависимостью `tls_keys.lua`) и `udp_gen.lua`. Оба без тестов и без лицензии, с пометками «Для ИИ»; точность отпечатков/протоколов не подтверждена. `quic_gen.lua` осмыслен, но **не новее нашего `quic_google`** и неполон как QUIC Initial (нет transport parameters).
3. **Есть сломанное/опасное:** `oob_split.lua` не загрузится под нашим LuaJIT (оператор `|`); `http_metodeol.lua` перекрывает stock `http_methodeol` и портит HTTP; `tcp_ts_negative.lua` — no-op; `fake_quic_retry.lua` и `write-test.lua` — не стратегии; `ipv6_ext_chain.lua` и `syn_fin_ack_probe.lua` — наброски/зонды.
4. **Менять stock-стратегии на эти файлы нельзя.** Максимум — opt-in лабораторные генераторы (tls_gen/udp_gen) после переделки и A/B; не в default preset и не в автообновление.
5. **Лицензии нет** (история — bulk upload + итерации генераторов, в tls_gen/udp_gen/tls_keys есть текст «Для ИИ»). Копировать код в наш репозиторий без разрешения автора нельзя; можно изучать идеи и форматы.

## 2. Таблица файлов

Статусы: **рабочий** — по статике исполним и использует существующий API; **набросок** — неполный/сомнительный; **пустышка** — не делает заявленного; **дубль** — повторяет stock или другой файл клона. Риск — при слепом подключении к нам.

| Файл | Что делает | Состояние | Польза | Риск |
|---|---|---|---|---|
| `tls_gen.lua` (839) | TLS ClientHello: 15+ профилей браузеров/утилит, домены, TLS 1.0–1.3, Kyber/ML-KEM, P-384, размер, ALPN, shuffle; `build_tls_clienthello` + `fake_tls_clienthello`. | Рабочий по статике; зависимости — `tls_keys.lua`, API 1.0.9; точность профилей не подтверждена. | **Высокая потенциально:** динамические CH для доменов/отпечатков, которых нет в 19 stock-блобах. | Средний: реальная ECDH и таймер в `tls_keys` (CPU); непроверенные «Chrome 155/Firefox 160»; нет LICENSE. |
| `udp_gen.lua` (1620) | UDP payloads: STUN/TURN, DNS, NTP, SRTP, RTCP/SRTCP, SNMP, DTLS, Noise, WireGuard, DHT, RakNet, Photon, Hazel, mDNS + обёртки KCP/TURN/DTLS/GUE. | Крупный рабочий код; API существуют; протоколы проверены выборочно. | **Высокая потенциально** для Discord/игр/UDP-фейков. | Средний–высокий: 1600 строк непроверенной логики, вероятные ошибки полей (SRTCP), нет LICENSE. |
| `quic_gen.lua` (212) | QUIC v1 Initial: TLS 1.3 CH в CRYPTO-фреймах, HKDF, AES-128-GCM, header protection, padding до 1200 B. | Рабочий в принципе; **неполный QUIC**: нет extension 0x0039 `quic_transport_parameters`; глобальный `_build_quic_initial`. | **Низкая:** наш `quic_google` — уже 1200-байтный аутентифицированный Initial (`AI_DOCS/ENGINEERING_NOTES.md:62-65`); выигрыш только в генерации под произвольный домен. | Низкий–средний: криптография на каждый вызов, нет проверок направления/payload, неполный CH. |
| `polymorph.lua` (195) | Случайно выбирает fake/SNI-mismatch/disorder/rsplit, меняет tls_mod, TTL, повторы. | Набросок: «адаптивность» мертва, мутирует `desync.arg`, off-by-one, крупный fake без сегментации. | Низкая: смесь stock-приёмов с рандомизацией. | Средний: непредсказуемое состояние аргументов, лишние пакеты; только эксперимент. |
| `random_split.lua` (176) | Случайные разрезы в host/endhost или по позициям; multi-part, disorder, fake/seqovl; функция `outline_random_split`. | Рабочий; **дубль** в `strategy_pack.lua:232`; имя файла не равно имени функции; слабый сид. | Низкая–средняя: идея рандомизации позиций. | Низкий: при загрузке с `strategy_pack` последний перекроет. |
| `chunked_payload_slow.lua` (131) | Дробит payload и шлёт куски one-shot таймерами с задержкой. | Рискованный эксперимент; **дубль** в `strategy_pack.lua:561,638`; таймеры не ограничены и не отменяются. | Низкая; автор сам пишет «требует доработки». | **Высокий:** при chunk=4/delay=50 для CH 517 B — ~130 таймеров на 6.5 с; для 1300 B — ~325 на 16 с. |
| `bounded_chunk_split.lua` (72) | Синхронно режет на куски с лимитами (chunk 32–1200, max_chunks 2–64), без таймеров, pcall. | Рабочий, аккуратный; при малом payload отправляет один кусок. | Низкая–средняя: безопасная замена `chunked_payload_slow` для опытов. | Низкий: при сбое после частичной отправки возвращает PASS (дубли); нет seqovl/fake. |
| `fake_tls_clone.lua` (33) | Копирует текущий CH, шлёт с badsum и TTL=8, дропает оригинал, cutoff. | Дубль stock `fake` + `tls_client_hello_clone`; **не делает tls_mod** (тот же SNI), шлёт CH одним пакетом даже > MSS. | Низкая: реальный SNI не меняется; для ML-KEM CH > MSS вероятна потеря. | Средний: ставка на ретрансмит; не для nodrop. |
| `fake_sni_mismatch_safe.lua` (105) | Берёт реальный CH, меняет SNI, шлёт fake с badsum/повторами, затем дробит реальный CH; pcall. | Рабочий wrapper; off-by-one; fake без сегментации. Воспроизводится stock-композицией `tls_client_hello_clone` + `fake:tls_mod=sni=…` + `fakedsplit`. | Низкая–средняя: fake, структурно равный реальному CH, с чужим SNI. | Низкий–средний: частичные отправки; не проверялся. |
| `fakedsplit_disorder_safe.lua` (125) | Упрощённый fakeddisorder: разрезы, seqovl числом, fake-паттерн перед сегментами, обратный порядок; pcall. | Рабочий; off-by-one; семантика `seqovl` иная, чем в stock (там marker); repeats умножаются. | Низкая: stock `fakeddisorder` умеет больше (nofake1..4, blob, optional, marker-seqovl). | Низкий–средний: частичные отправки; дубль. |
| `fake_ip_misdetection.lua` (156) | Fake с подменой IPv4 dst/src, IPv6 dst, TCP-портов, TTL/autottl, tls_mod, ipfrag; лимит fake на соединение; функция `fake_ip_misdirection`. | Эксперимент; **новый примитив** (stock tuple не меняет). Имя файла не равно функции; IPv6 по умолчанию не получает TTL; нет тестов. | Низкая–средняя, не доказана: fake уходит из tuple — DPI может его игнорировать. | Средний: спуфинг адресов/портов; только изолированный lab. |
| `multisplit_pattern.lua` (58) | Режет payload перед каждым вхождением hex-паттерна (по умолчанию `1603`). | Рабочий; `seqovl` читается, но **не используется**; при паттерне в позиции 1 возможен пустой сегмент. | Низкая–средняя: повторяющиеся маркеры; stock просит явные позиции. | Низкий. |
| `oob_split.lua` (49) | Пытается OOB: 1-байтовый URG-сегмент, затем split. | **Сломан:** `oob_split.lua:19` использует Lua 5.3 `|` — под LuaJIT это ошибка загрузки. Логика OOB не stock (нет SYN-проверки, th_urp, seq-1). | Нет. | **Высокий:** не загружать. |
| `http_metodeol.lua` (23) | Меняет HTTP-метод (GET→EGT), шлёт с seq 0, дропает оригинал. | **Сломан/вреден:** имя файла с опечаткой, функция `http_methodeol` **конфликтует со stock** (`lua/zapret-antidpi.lua:186`); нет replay_first/fooling; невалидный метод уйдёт серверу. | Нет. | **Высокий:** перекрывает stock; ломает HTTP. |
| `ipv6_ext_chain.lua` (15) | Копия payload + `apply_fooling`, badsum, drop, cutoff. | Пустышка/набросок: сам **не добавляет** IPv6 exthdr, полагается на аргументы `ip6_*` (их уже умеет stock); нет replay_first; комментарии-заглушки. | Нет: имя не соответствует функции. | Низкий–средний. |
| `syn_fin_ack_probe.lua` (13) | Шлёт SYN+FIN (без ACK) с badsum, оригинал не дропает. | Набросок; не обход; нет SYN/replay-проверок; возвращает PASS. | Нет для обхода; только диагностический зонд. | Низкий–средний: аномальные пакеты. |
| `tcp_ts_negative.lua` (17) | Пытается сдвинуть TCP timestamp на -600000. | **No-op:** поля `dis.tcp.tcp_ts` в диссекте нет (TS — это option; stock применяет `tcp_ts` как fooling-аргумент, `lua/zapret-lib.lua:938,1027-1034`). Нет replay_first. | Нет. | Низкий. |
| `adaptive_sni.lua` (76) | Fake как stock `fake` с `tls_mod=rnd,dupsid,sni=<random из пула>`, затем split реального CH. | Не adaptive: пул константный, обратной связи нет; off-by-one; fake без сегментации; дубль fake+multisplit. | Низкая–средняя: рандомизация SNI в fake. | Низкий–средний. |
| `fake_quic_retry.lua` (1) | Строка `--lua-desync=fake:blob=fake_quic_retry:repeats=2`. | **Пустышка:** блоб `fake_quic_retry` в клоне нигде не определён; файл ничего не делает. | Нет. | Низкий: при использовании — blob unavailable. |
| `discord_voice.lua` (25) | Задаёт key/hostkey/udp_out/udp_in/fails/time и вызывает stock `circular()`. | Рабочий, но **не payload**; требует `strategy=N` на последующих инстансах, иначе `circular` упадёт. | Низкая: stock `circular` уже это умеет. | Низкий. |
| `write-test.lua` (1) | При загрузке пишет `test` в 3 файла (относительный, `D:/zapret2-adaptive-engine-refactored/...`, `/cygdrive/d/...`). | **Не стратегия**, диагностика; срабатывает на `--lua-init`. | Нет. | **Высокий для запуска:** побочная запись файлов, dev-пути. |

## 3. Баги и несовместимости (с доказательствами)

### 3.1. LuaJIT: `oob_split.lua` не загрузится
- `winws2.exe` 1.0.9 — LuaJIT 2.1 (в бинарнике строки `LuaJIT 2.1.1756211046`, `Lua 5.1`; upstream `docs/manual.en.md:1080`: GitHub-сборки на LuaJIT без FFI).
- `oob_split.lua:19`: `dis.tcp.th_flags = dis.tcp.th_flags | 0x20` — `|` есть только в Lua 5.3; LuaJIT 2.1 его не поддерживает. Ошибка парсинга всего файла при `--lua-init`.
- Остальные проверенные файлы не содержат Lua 5.3-only операторов (строгий скан кода без комментариев). tree-sitter-lua парсит все 21 файл с 0 ошибок, потому что грамматика покрывает 5.3, — одной проверки парсером недостаточно.

### 3.2. Имена и конфликты
- `http_metodeol.lua:1` определяет `http_methodeol` — имя совпадает со stock `lua/zapret-antidpi.lua:186`. Подключение после `zapret-antidpi.lua` молча заменит stock; до — stock перекроет его. Имя файла с опечаткой (`metodeol`), `--lua-desync=http_metodeol` функцию не найдёт.
- `random_split.lua:68` определяет `outline_random_split` (не `random_split`); то же имя в `strategy_pack.lua:232` — победит последний загруженный.
- `fake_ip_misdetection.lua:56` определяет `fake_ip_misdirection`; `ipv6_ext_chain.lua:1` — `ip6_ext_chain`; `fake_quic_retry.lua` и `write-test.lua` функций не содержат.
- `chunked_payload_slow.lua:2,110` дублирует `chunked_payload_slow`/`chunked_sender_timer` из `strategy_pack.lua:561,638`.
- У `tls_gen.lua`/`udp_gen.lua` новых конфликтных имён со stock нет.

### 3.3. Off-by-one относительно `resolve_multi_pos`
`resolve_multi_pos` возвращает 1-based позиции, которые stock трактует как **начало следующего сегмента** (`lua/zapret-antidpi.lua:600-603`: `pos_start = pos[i]`, `pos_end = pos[i+1]-1`). В клоне та же позиция используется как **включительный конец** (`stop = positions[i]`), т.е. разрез на 1 байт позже: `adaptive_sni.lua:56-72`, `fake_sni_mismatch_safe.lua:40-57,85-100`, `fakedsplit_disorder_safe.lua:28-45,65-83`, `oob_split.lua:28-45`, `polymorph.lua:81-83,95-105`. Корректно сделано в `random_split.lua:42` (`p-1`) и `multisplit_pattern.lua:29` (`pos-1`), что подчёркивает ошибку. Для `pos=2` split будет после 2-го байта, а не перед ним.

### 3.4. `tcp_ts_negative.lua` — фактически пустышка
`tcp_ts_negative.lua:5-8` проверяет и меняет `dis.tcp.tcp_ts`; такого поля нет: `dis.tcp` содержит `th_*` и `options`, а TS — option `TCP_KIND_TS`; stock применяет `tcp_ts` через fooling (`lua/zapret-lib.lua:938,1027-1034`). Ветка никогда не выполняется. Плюс нет replay_first.

### 3.5. `http_metodeol.lua` — конфликт и порча HTTP
Строка `:3` — комментарий-заглушка «стандартные проверки и replay_first»; в коде их нет. `:12-17` меняет метод на перестановку первых букв (`GET`→`EGT`) и шлёт с seq 0; `:18-20` дропает оригинал и делает cutoff. Нет TTL/badsum-fake: сервер получит невалидный HTTP-метод. Это не stock `http_methodeol` (`zapret-antidpi.lua:186-213`), который делает другую операцию и возвращает VERDICT_MODIFY. **Не подключать.**

### 3.6. `fake_ip_misdetection.lua`: IPv6 и смысл подмены
`:113-120` при отсутствии `ip_autottl` задаёт только `over.ip_ttl = 8`. `apply_fooling` для IPv4 читает `ip_ttl`, для IPv6 — `ip6_ttl` (`lua/zapret-lib.lua:1080-1087`); без явного `ip6_ttl` fake IPv6 уходит с исходным hop limit, а без `ip6_dst` — на реальный адрес. Подмена dst/src/портов (`:92-110`) выводит fake из 5-tuple: DPI, привязанный к соединению, может его игнорировать; польза не доказана. Это единственный новый примитив среди малых стратегий, но только для lab/A-B.

### 3.7. `oob_split.lua` — не stock OOB
Stock `oob` (`zapret-antidpi.lua:1195-1287`) требует начало соединения (SYN), вставляет OOB-байт в payload, уменьшает outgoing seq на 1, выставляет `th_urp`, использует `rawsend_dissect_segmented`. В клоне `:18-26` шлёт отдельный 1-байтовый пакет с `payload = 0x00` и тем же `th_seq`, только с URG (`:19`), без `th_urp`; затем `:35-45` шлёт split. Проверки SYN нет, несмотря на комментарий `:3`. `opts.reconstruct.ip_ttl` (`:23`) — не опция reconstruct (там только `keepsum/badsum/ip6_*`, `manual.en.md:2156-2164`), TTL не применится. Даже после замены `|` на `bitor` это не OOB.

### 3.8. Таймеры/ресурсы
- `chunked_payload_slow.lua:36-37,85-100`: дефолты chunk=4/delay=50; на каждый кусок one-shot таймер с задержкой `delay_ms*i`, лимита нет; data хранит `desync` и `opts`. ~130 таймеров до 6.5 с для 517 B; ~325 до 16.3 с для 1300 B; не отменяются при закрытии.
- `tls_keys.lua:308-331` создаёт периодический `tls_keys_refill` (200 мс) и генерирует настоящие ключи; глобальный побочный эффект и фоновая нагрузка. Для fake, где DPI не проверяет ECDH-точку, криптография избыточна.
- `polymorph.lua:21-25,163-166`: `POLY_STATE.fail_count` нигде не увеличивается, ветка недостижима; `:52-56` навсегда меняет `desync.arg.tcp_seq/tcp_ack/tcp_ts_up`; `:51,67` не проверяют, что `tls_mod_shim` вернул строку.

### 3.9. Прочее
- `quic_gen.lua:25-51`: в CH нет extension `quic_transport_parameters` (0x0039), обязательного для QUIC (RFC 9001). Наш `quic_google` — 1200 B аутентифицированный Initial с TP 0x0039 (`AI_DOCS/ENGINEERING_NOTES.md:62-65`).
- `quic_gen.lua:74-86`: `dcid_len/scid_len/crypto` проверяются только диапазоном, без integer/floor.
- `udp_gen.lua:1019-1023` (SRTCP): длина RTCP задаётся как для обычного RTCP (`sr=6`, `rr=7`, `nack=3`, `pli=2`, `twcc=n`), но SRTCP добавляет 4-байтовый index и 16/10-байтный тег; по RFC 3711 длина должна их учитывать. Похоже на баг, требует проверки эталоном.
- `tls_gen.lua:116`: дублирующийся `0x0805` в `APPLE_SIGALGS`; `:649` проверяет только общую длину домена, не длину метки/DNS; точность профилей (`trust_anchors`, `alps`, ECH) не сверена с захватами.
- `multisplit_pattern.lua:38`: `seqovl` читается, но не используется; при вхождении в позиции 1 (`:29`) возможен пустой первый сегмент.

## 4. Совместимость с API 1.0.9 / lua_compat 6
**Неопределённых функций статический скан не нашёл.** Все вызовы разрешаются в stock функции (`rawsend_payload_segmented`, `rawsend_dissect_ipfrag`, `rawsend_dissect`, `rawsend_opts_base/rawsend_opts`, `reconstruct_opts`, `desync_opts`, `apply_fooling`, `direction_check`, `direction_cutoff_opposite`, `payload_check`, `replay_first/replay_drop/replay_drop_set`, `instance_cutoff_shim`, `tls_mod_shim`, `blob/blob_or_def/blob_exist`, `pattern`, `resolve_multi_pos/resolve_range`, `delete_pos_1`, `desync_timer_name`, `deepcopy`, `parse_hex`) и документированные C-функции 1.0.9 (`bu8/16/24/32`, `bcryptorandom`, `brandom_az/az09`, `bitxor/bitrshift/bitor/bitand`, `hash`, `aes`, `aes_gcm`, `clock_gettime`, `getpid`, `timer_set`, `DLOG`); новые глобалы — `tls_key_share`, `build_udp_payload`, `fake_udp`, `fake_tls_clienthello`, `build_tls_clienthello`, `fake_quic_initial`, `_build_quic_initial`.
**Выдуманных имён функций нет**, но есть несоответствия полей/семантики: `dis.tcp.tcp_ts` (§3.4), `opts.reconstruct.ip_ttl` (§3.7), понимание `resolve_multi_pos` (§3.3), отсутствие `th_urp` в OOB. `clock_gettime` в `random_split.lua:5-7` и `polymorph.lua:28-30` использует только первый возврат (секунды), наносекунды отбрасываются — сид слабее задуманного, но не ошибка загрузки.

## 5. Что реально новое по сравнению со stock
- **TLS-генерация на лету** (`tls_gen`): у нас 19 статических TLS-блобов и `fake_default_tls` (Firefox без Kyber); клон собирает CH под 15+ отпечатков, домены/ALPN/размер/kyber/curve. Новое, но выигрыш зависит от того, различает ли DPI отпечатки; в текущих обходах stock-блобы уже работают.
- **UDP-протоколы** (`udp_gen`): STUN/TURN, DNS, NTP, SRTP/SRTCP, SNMP, DTLS, Noise, WireGuard, DHT, RakNet, Photon, Hazel, mDNS. В stock такого покрытия почти нет; самое заметное новое.
- **QUIC Initial** (`quic_gen`): криптографически похож, но без TP и stock `quic_google` уже валиден; новизна только в произвольном домене/DCID.
- **Малые стратегии**: новых примитивов почти нет. `fake_tls_clone` = stock clone+fake; `fake_sni_mismatch_safe` = stock `tls_client_hello_clone` + `fake:tls_mod=sni=` + `fakedsplit`; `fakedsplit_disorder_safe` = упрощённый stock `fakeddisorder`; `adaptive_sni` = stock fake+multisplit; `random_split`/`multisplit_pattern` — вариации разреза; `fake_ip_misdetection` — единственный новый примитив (tuple spoofing), польза не доказана.

## 6. Топ-3 кандидата на адаптацию
1. **`tls_gen.lua` + `tls_keys.lua` (условно, лабораторный генератор).** Самый цельный и потенциально полезный артефакт. Сначала проверить, различает ли наш DPI JA3/отпечатки и нужен ли динамический SNI. Перед адаптацией: (а) убрать настоящую ECDH/таймер — для fake достаточно случайных байтов нужной длины (32/65/97/133, 1216 для ML-KEM-гибрида), DPI точку не валидирует; (б) валидация меток/ALPN + юнит-тесты структуры CH; (в) сверка с реальными захватами; (г) A/B против `google_tls`. Без (а) риск CPU в трафик-потоке. Объём: ~1–2 дня + A/B.
2. **`udp_gen.lua` (выборочно).** Наибольшая новизна для Discord/игр/UDP. Не тащить целиком: выделить 4–6 протоколов (STUN/TURN, DNS, WireGuard, SRTP/SRTCP, DTLS, Discord IP discovery), golden-тесты/разбор полей, исправить SRTCP length, проверить размеры/обёртки и `blob2` для DTLS. Только opt-in, не default. Объём: ~2–4 дня.
3. **`fake_sni_mismatch_safe.lua` (идея/безопасная обвязка; не срочно).** Единственная малая стратегия, которую можно условно рассматривать: fake из реального CH с чужим SNI + pcall-фолбэки. Воспроизводится stock-композицией; при выигрыше в A/B портировать в stock-стиль: исправить off-by-one (`stop = cut-1`, пропускать cut=1), сегментировать fake, не терять оригинал при частичном сбое. Объём: часы–1 день.
**Вне топ-3, но с идеей:** `random_split.lua` (рандомизация позиций), `bounded_chunk_split.lua` (безопасный chunk-split для опытов), `fake_ip_misdetection.lua` (новый примитив, но не для прода без A/B).

## 7. Что выбросить / не подключать
- **Немедленно:** `oob_split.lua` (LuaJIT parse error; логика не OOB), `http_metodeol.lua` (конфликт со stock + порча HTTP), `tcp_ts_negative.lua` (no-op), `write-test.lua` (запись файлов), `fake_quic_retry.lua` (пустышка без блоба).
- **Не как стратегии:** `ipv6_ext_chain.lua`, `syn_fin_ack_probe.lua`, `discord_voice.lua` (только обёртка), `chunked_payload_slow.lua` (неограниченные таймеры), `polymorph.lua` (рандом + мутация состояния).
- **Дубли/слабее stock:** `fake_tls_clone.lua`, `adaptive_sni.lua`, `fakedsplit_disorder_safe.lua`, `fake_sni_mismatch_safe.lua` (как продукт; идею можно), `multisplit_pattern.lua` (после фикса seqovl), `random_split.lua` (дубль и неверное имя), `quic_gen.lua` (архивировать: stock `quic_google` закрывает задачу).
- **Не включать парой:** `random_split.lua` + `strategy_pack.lua`; `chunked_payload_slow.lua` + `strategy_pack.lua`; `http_metodeol.lua` + `zapret-antidpi.lua`.

## 8. Рекомендации по переделке
1. Не менять default preset и не публиковать; сначала копии в audit/lab-профиль, затем A/B. Не копировать код без разрешения автора (LICENSE нет).
2. `tls_gen`: заменить настоящую криптографию на случайные заглушки нужной длины, убрать `tls_keys`/таймер; добавить тесты структуры CH для каждого fingerprint×tls_ver и сверку с реальными capture; A/B на заблокированных/разрешённых доменах. При желании оставить реальные ключи — генерировать офлайн/в пул с лимитом, не в трафик-потоке.
3. `udp_gen`: разбить на модули; добавить эталонные тесты (DNS/STUN/DTLS/WireGuard, SRTCP length, wrappers overhead, mtu 20/548/1200/1472, blob2); выбрать 4–6 профилей; не показывать остальные как рабочие.
4. Малые стратегии: если адаптировать — на stock-хелперах, с исправлением позиций, сегментацией fake и сохранением оригинала при частичных сбоях; не использовать имена stock (`http_methodeol`); добавить таблицу «файл → функция».
5. Зафиксировать provenance (commit `0c6d5c4`, автор, отсутствие LICENSE); при переносе — только переписанные идеи/форматы.

## 9. Безопасность
- **Сеть/сервисы:** в проверенных файлах нет HTTP-клиентов, сокетов, `require/load/loadstring`, `os.execute`, `dofile`, загрузки файлов; они формируют payload и шлют пакеты через API движка. Но `write-test.lua` пишет файлы.
- **ФС:** `write-test.lua:1` — `io.open` для 3 путей на этапе `--lua-init`; не запускать. В winws2 опасные `io.popen`/`os.execute` удалены, но `io.open` может оставаться; sandbox не гарантирован.
- **Глобальные эффекты:** `tls_keys.lua:331` — постоянный таймер; `chunked_payload_slow.lua:88` — сотни таймеров на соединение; `polymorph.lua:52-56` мутирует `desync.arg`; `write-test` пишет на диск; `_build_quic_initial` — новый глобал.
- **Аномальные пакеты:** `fake_ip_misdetection` (спуфинг IP/портов), `syn_fin_ack_probe` (SYN+FIN), `http_metodeol` (невалидный HTTP), `oob_split` (URG без th_urp). Только изолированный стенд.
- **Целостность:** `http_metodeol` перекрывает stock; `random_split`/`chunked_payload_slow` конкурируют с `strategy_pack`; загружать по одному в известном порядке.
- **Запуск:** ни один файл не исполнялся; реальные ошибки парсинга LuaJIT (кроме `oob_split`) и рантайм-ошибки не исключены. Для допуска — копия в lab с логом.

## 10. Что не проверялось
- Не запускались winws2 с этими скриптами (кроме `winws2 --version`); не проверялись загрузка под LuaJIT, рантайм, on-wire, влияние на DPI, packet capture, A/B, CPU/латентность, IPv6/WinDivert.
- Не проверялась криптография `quic_gen` исполнением; не сверялись TLS-отпечатки `tls_gen` с реальными браузерами; не проверялись все профили `udp_gen` (выборочно STUN/DNS/NTP/SRTP/DTLS/DHT/WireGuard/RakNet/Hazel; SRTCP — подозрение, не подтверждено эталоном); не проверялась математика `tls_keys`.
- Не аудировались `adaptive_engine*.lua`, `domain*.lua`, `strategy_pack.lua` (другой агент); пересечения отмечены только по именам/строкам.
- Не проверялись лицензия/происхождение глубже git-истории; LICENSE отсутствует; не проверялось соответствие `fake_quic_retry` внешнему блобу.
- Не проверялись `presets/*.txt`, `core/*.py` на интеграцию (кроме чтения `presets/default.txt`); запись в `Zapret-2-GUI` не производилась.

## 11. Быстрая карта доказательств
| Тема | Клон | Наш stock/движок |
|---|---|---|
| Конфликт http_methodeol | `http_metodeol.lua:1` | `lua/zapret-antidpi.lua:186` |
| LuaJIT pipe | `oob_split.lua:19` | winws2 1.0.9 LuaJIT 2.1; `docs/manual.en.md:1080` |
| Семантика позиций | `adaptive_sni.lua:66-72`, `fake_sni_mismatch_safe.lua:85-100`, `fakedsplit_disorder_safe.lua:65-83`, `polymorph.lua:95-105`, `oob_split.lua:35-45` | `lua/zapret-antidpi.lua:600-603`; `docs/manual.en.md:2399-2407` |
| tcp_ts — fooling, не поле | `tcp_ts_negative.lua:5-8` | `lua/zapret-lib.lua:938,1027-1034`; `docs/manual.en.md:1535-1549` |
| Stock fake сегментирует | `adaptive_sni.lua:55`, `fake_tls_clone.lua:29`, `fake_sni_mismatch_safe.lua:71` | `lua/zapret-antidpi.lua:564`; `lua/zapret-lib.lua:1251-1307` |
| Stock fake/OOB | `fake_tls_clone.lua:4-33`, `oob_split.lua:4-49` | `lua/zapret-antidpi.lua:545-569`, `1195-1287` |
| Таймеры | `chunked_payload_slow.lua:85-100`; `tls_keys.lua:322-331` | `timer_set`: `manual.en.md:2507-2519` |
| QUIC TP | `quic_gen.lua:25-62` (нет 0x0039) | `AI_DOCS/ENGINEERING_NOTES.md:62-65`; stock `quic_google` 1200 B |
| SRTCP length | `udp_gen.lua:1004-1024` | RFC 3711 §3.4 (не проверено исполнением) |
| Blob не определён | `fake_quic_retry.lua:1` | grep по клону — только эта строка |
| Запись файлов | `write-test.lua:1` | engine убирает io.popen/os.execute, но не обязательно io.open |

*Отчёт подготовлен для приватного разбора; ничего не публиковалось и не коммитилось. Временные скрипты анализа лежат рядом.*