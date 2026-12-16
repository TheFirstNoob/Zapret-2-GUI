# Strategy Guide — как искать и тестировать обход DPI

> Обновлено 2026-12-16 (движок 1.0.9). Основные правила — `AGENTS.md`;
> текущее состояние — `../STATE.md`; источники/история — `ENGINEERING_NOTES.md`.

## 0. Ключевые правила

- **GGC/TLS-CH-класс (2026-11):** TCP/80/ICMP к локальным GGC-узлам
  googlevideo живы, но TLS-хендшейк блокируется для видео-SNI (проходит
  только whitelist-SNI). fake/split такой маршрут НЕ лечат — это route-class,
  как SYN-блок. Видео живо только по QUIC/h3; не советовать «отключить QUIC».
  Детали — `YOUTUBE_VIDEO_STALL_2026-11.md`.
- **C-side `--payload` по умолчанию `all`**, но Lua-функции без `:payload=`
  матчат только known-payload. TLS — `tls_client_hello`, HTTP — `http_req`,
  QUIC — `quic_initial`, Discord voice — `discord_ip_discovery`;
  unknown UDP — `:payload=all` в конкретной lua-desync.
- **`repeats`:** Discord 8, YouTube 6, General TCP 8, QUIC без повторов.
  Не увеличивать «на всякий случай». Это исторические ориентиры, а не A/B
  под шум: при разбросе ~50% между прогонами для A/B нужна медиана минимум
  из 3 (`ENGINEERING_NOTES.md` §2.11).
- **`nodrop` на SNI-блоках ломает цель:** оригинал идёт за фейком, DPI
  видит оба. Discord-блоки — в drop-режиме.
- **`tcp_ts` — только на fake;** на multisplit запрещён (PAWS).
- **Debug:** `--debug=@log`/`--debug=1` — рабочие режимы; дорого, для
  службы лучше файл. `--debug=1` не ломает захват.

## default.txt

Базовый пресет для большинства проверенных сетей. Это не гарантия на любом
маршруте: проблемный регион/провайдер может требовать отдельного профиля.

7 блоков:

- Discord Voice (UDP 19294-19344, 50000-50100)
- Discord Media TCP (2053, 2083, 2087, 2096, 8443)
- Discord TCP tls (443)
- Google TCP tls (443)
- General TCP (80, 443)
- QUIC Google (UDP 443)
- QUIC General (UDP 443)

## Как тестировать

**Видео YouTube (2026-11):** плеер — SABR-only, per-format `videoplayback`
URL в player-response нет; проверять видео нужно отдельно от страницы
(InnerTube/SABR-поток + h3-проба), а не только `curl https://www.youtube.com/`.
`curl`-статус страницы не доказывает работу видео.
```powershell
taskkill /F /IM winws2.exe 2>$null
# запустить профиль через GUI
curl.exe -4 -s -m 8 -H "User-Agent: Mozilla/5.0" -o NUL -w "%{http_code}" https://discord.com/ https://www.youtube.com/ https://www.google.com/
```

- Только `curl.exe`, не aiohttp (IPv6 даёт ложные TIMEOUT).
- `-4 -s -m 8`, реалистичный браузерный UA.
- `www.google.com` — канарейка; Discord/YouTube/Google — основные цели.
- QUIC-класс проверять браузером/отдельной H3-пробой, не TCP-статусом.
- Тестер может быть зелёным при SYN-блоке на конкретный эндпоинт: он
  проверяет не все IP, которые использует клиент.

## Справочник winws2

```
--wf-tcp-out PORT,...      перехват TCP
--wf-udp-out PORT,...      перехват UDP
--wf-tcp-empty=1           перехват пустых ACK (нужно для точного -nN)
--ipcache-hostname=1       IP→hostname кэш (эксперим.; для hostlist+zero-phase)
--lua-init @file.lua       загрузка Lua (только форма =)
--blob NAME:@path | 0xHEX  блоб из файла или inline-hex (NAME — Lua identifier;
                           fake_default_tls/http/quic — встроенные, не объявлять)
--template[=NAME]          профиль-шаблон (не попадает в рабочий список)
--import=NAME              скопировать настройки шаблона в текущий профиль
--new                      новый профиль
--filter-tcp / -udp PORT   фильтр портов (list-параметр: при import добавляется)
--filter-l7 PROTO          L7-протокол
--hostlist=file            include (несколько файлов объединяются)
--hostlist-exclude         exclude
--out-range=<mode>...      счётчик-фильтр исходящих: -dN, -sN, -nN, x, a
--in-range=<mode>...       счётчик-фильтр входящих (дефолт x)
--payload=TYPE             тип пакета (дефолт C-side: all; Lua: known)
```

Lua-desync функции: `fake`, `multisplit`, `multidisorder`, `fakedsplit`,
`send` (копия dissect + PASS; `delay=`), `udplen` (`increment`;
`min`/`max` — фильтры длины L4 payload, не клэмпы; `pattern`),
`wssize` (`wsize`; `scale` — TCP window-scale опция, только уменьшение;
`forced_cutoff`), `tls_client_hello_clone`.
Параметры: `blob`, `tcp_ts` (только fake), `pos` (zero-based; маркеры `1`,
`host`, `endhost`, `sld`, `endsld`, `midsld`, `sniext`, `extlen`, ±N),
`seqovl`, `nodrop` (не на SNI), `repeats`, `tls_mod` (`rnd,dupsid,rndsni,
sni=domain,padencap`). Проверка на 1.0.9 (ранее 1.0.8) и детали — `ENGINEERING_NOTES.md` §2.12, CHANGELOG 0.14.

## Что такое фейк

Фейк — не шифрование и не подпись. Это байты ClientHello, которые движок
подставляет в поток, чтобы ТСПУ увидел доминирующий SNI.

1. `fake:blob=X` отправляет блоб с уменьшенным `tcp_ts`; сервер отбрасывает
   его по PAWS, а DPI без PAWS видит фейк раньше настоящего hello.
2. `multisplit:pos=1:seqovl=681:seqovl_pattern=google_tls` режет настоящий
   hello, сдвигает первую часть по seq и заполняет окно байтами блоба.
3. `repeats` увеличивает долю SNI фейка: DPI классифицирует по
   доминирующему SNI, а не по «красоте» отдельного пакета.

Требования к блобу: валидный ClientHello и SNI внутри. JA3, набор шифров,
GREASE/padding на обход не влияют (в пределах наших замеров). Крупный блоб
даёт лишний сегмент/трафик; `tls_mod=rnd,dupsid` даёт вариативность на
сессию. Проверка: `python tools/tls_blob_report.py`.

## Файлы

```
bin/winws2.exe                          v1.0.9 (0.14; 0.13 — 1.0.8)
lua/zapret-lib.lua, zapret-antidpi.lua  база/desync
blobs/*.bin                            фейки
lists/list-general.txt                 общий список
lists/list-google.txt                  Google
lists/list-discord.txt                 Discord
lists/list-exclude.txt                 исключения
```

## Исторические заметки

Сжаты в `ENGINEERING_NOTES.md`; полные исходники — в git-истории
(`0bd6626^:AI_DOCS/archive/`). Текущие правила — выше и в `AGENTS.md`.
